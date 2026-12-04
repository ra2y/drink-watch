import cv2
import numpy as np


def bartender(person, zone):
    mask = person.get('mask')
    if zone is None or mask is None or len(mask) < 3:
        return False
    bottom = mask[:, 1].max()
    top = mask[:, 1].min()
    lower = mask[mask[:, 1] >= bottom - (bottom - top) * 0.1]
    return bool(len(lower)) and all(cv2.pointPolygonTest(zone, (float(x), float(y)), False) >= 0 for x, y in lower)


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
