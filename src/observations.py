import cv2
import numpy as np


def bartender(person, zone):
    mask = person.get('mask')
    if zone is None or mask is None or len(mask) < 3:
        return False
    ys = mask[:, 1]
    bottom = float(ys.max())
    top = float(ys.min())
    height = bottom - top
    if height <= 0:
        return False
    lower = mask[ys >= bottom - height * 0.2]
    if len(lower) == 0:
        return False
    body = mask[ys <= top + height * 0.7]
    body_width = float(body[:, 0].max() - body[:, 0].min()) if len(body) else 0.0
    lower_width = float(lower[:, 0].max() - lower[:, 0].min())
    # A reaching arm is the narrow lowest part of the mask; feet span the body.
    if body_width > 0 and lower_width < body_width * 0.45:
        return False
    return all(cv2.pointPolygonTest(zone, (float(x), float(y)), False) >= 0 for x, y in lower)


def contacts(hand_points, drinks):
    result = {}
    for drink in drinks:
        mask = drink.get('mask')
        if mask is None or len(mask) < 3:
            continue
        for person, points in hand_points:
            if any(cv2.pointPolygonTest(mask, (float(x), float(y)), True) >= -5 for x, y in points):
                result.setdefault(drink['track_id'], set()).add(person)
    return result
