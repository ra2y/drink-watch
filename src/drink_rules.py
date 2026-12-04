"""Maintain drink ownership from observed contacts and attention estimates."""


class DrinkRules:
    def __init__(self):
        self.drinks = {}

    def update(self, drink_id, contacts, bartenders, attention, visible_people):
        state = self.drinks.setdefault(drink_id, {'owner': None, 'previous': set(), 'handoff': None, 'alerts': {}})
        contacts, bartenders = set(contacts), set(bartenders)
        owner = state['owner']
        events = []
        previous = state['previous']
        handoff = state['handoff']
        if handoff and handoff[0] not in contacts:
            giver, recipient = handoff
            if recipient in contacts:
                state['owner'] = recipient
                owner = recipient
            else:
                state['owner'] = None
                owner = None
                events.append('ownership_unknown')
            state['handoff'] = None
        givers = contacts & bartenders
        if owner in contacts and attention.get(owner) is True:
            givers.add(owner)
        recipients = contacts - givers
        if len(givers) == 1 and len(recipients) == 1:
            giver, recipient = next(iter(givers)), next(iter(recipients))
            if giver not in previous or recipient not in previous:
                state['handoff'] = (giver, recipient)
        alerts = {}
        for person in contacts - bartenders:
            if person == owner or (state['handoff'] and person == state['handoff'][1]):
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
            if state['alerts'].get(person) != kind:
                events.append(kind)
        state['alerts'] = alerts
        state['previous'] = contacts
        return events
