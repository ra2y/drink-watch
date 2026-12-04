"""Colors and labels for the rule state drawn on the processed frame."""


def person_color(is_bartender, suspicious):
    if is_bartender:
        return (0, 255, 0)
    if suspicious:
        return (0, 0, 255)
    return (255, 0, 0)


def drink_overlay(owner, attention, alerts, identity_uncertain, contact_uncertain):
    owner_label = 'unknown' if owner is None else str(owner)
    attention_label = {True: 'watching', False: 'away', None: 'unknown'}[attention if owner is not None else None]
    text = f"owner {owner_label} attention {attention_label}"
    if identity_uncertain:
        text += " ID unknown"
    kinds = set(alerts.values()) if isinstance(alerts, dict) else set(alerts)
    if 'suspicious_contact' in kinds:
        text += " suspicious"
    if contact_uncertain or identity_uncertain or kinds - {'suspicious_contact'}:
        text += " review"
    return text
