"""Maintain drink ownership from observed contacts and attention estimates."""
import time

DRINK_DROPOUT_TOLERANCE = 1.0


class DrinkRules:
    def __init__(self):
        self.drinks = {}

    def missing(self, visible_drinks):
        unknown = []
        now = time.monotonic()
        for drink_id, state in list(self.drinks.items()):
            if drink_id in visible_drinks:
                state.pop('missing_since', None)
            else:
                missing_since = state.setdefault('missing_since', now)
                if (now - missing_since > DRINK_DROPOUT_TOLERANCE and
                        (state['handoff'] is not None or state['owner'] is not None)):
                    state['owner'] = None
                    state['handoff'] = None
                    unknown.append(drink_id)
                state['alerts'] = {}
                if now - missing_since > DRINK_DROPOUT_TOLERANCE:
                    self.drinks.pop(drink_id)
        return unknown

    def update(self, drink_id, contacts, bartenders, attention, visible_people,
               uncertain_people=(), ambiguous=False):
        state = self.drinks.setdefault(
            drink_id, {'owner': None, 'handoff': None, 'alerts': {}, 'recent_alerts': {}})
        now = time.monotonic()
        contacts = set(contacts) - set(uncertain_people)
        bartenders, visible_people = set(bartenders), set(visible_people)
        uncertain_people = set(uncertain_people)
        events = []
        state['recent_alerts'] = {key: seen for key, seen in state['recent_alerts'].items()
                                  if now - seen <= 1.0}
        if state['owner'] in uncertain_people:
            state['owner'] = None
            state['handoff'] = None
            events.append('ownership_unknown')

        def clear_owner():
            pending = state['handoff'] is not None or state['owner'] is not None
            state['handoff'] = None
            state['owner'] = None
            if pending and 'ownership_unknown' not in events:
                events.append('ownership_unknown')

        handoff = state['handoff']
        if handoff and (ambiguous or handoff[0] not in visible_people):
            clear_owner()
        elif handoff:
            giver, recipient, giver_is_bartender = handoff
            giver_ok = giver_is_bartender or attention.get(giver) is True
            if not giver_is_bartender and giver in contacts and attention.get(giver) is not True:
                state['handoff'] = None
            elif contacts == {giver, recipient}:
                if not giver_ok:
                    state['handoff'] = None
            elif contacts == {recipient} and giver_ok:
                state['owner'] = recipient
                state['handoff'] = None
            elif contacts == {recipient} or contacts == {giver}:
                state['handoff'] = None
            else:
                clear_owner()

        owner = state['owner']
        givers = contacts & bartenders
        if owner in contacts and attention.get(owner) is True:
            givers.add(owner)
        recipients = contacts - givers
        if state['handoff'] is None and not ambiguous and len(givers) == 1 and len(recipients) == 1:
            giver = next(iter(givers))
            state['handoff'] = (giver, next(iter(recipients)), giver in bartenders)
        elif len(givers) >= 1 and len(recipients) > 1:
            clear_owner()

        owner = state['owner']
        alerts = {}
        for person in contacts - bartenders:
            handoff = state['handoff']
            if person == owner or (handoff and person == handoff[1]):
                continue
            if owner is None:
                kind = 'ownership_unknown'
            elif owner not in visible_people or attention.get(owner) is False:
                kind = 'suspicious_contact'
            elif attention.get(owner) is None:
                kind = 'attention_unknown'
            else:
                continue
            alerts[person] = kind
            key = (person, kind)
            # shortcut: a one-second contact gap is treated as detector flicker; calibrate with footage.
            last_seen = state['recent_alerts'].get(key)
            if state['alerts'].get(person) != kind and (last_seen is None or now - last_seen > 1.0) and kind not in events:
                events.append(kind)
            state['recent_alerts'][key] = now
        state['alerts'] = alerts
        return events
