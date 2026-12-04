import json
import os
import tempfile
from pathlib import Path

import cv2
import numpy as np

NAMES = ('till_zone', 'bartender_zone')


def validate_zones(data, width=None, height=None):
    if not isinstance(data, dict) or set(data) != set(NAMES):
        raise ValueError('Both zones are required.')
    zones = {}
    for name, points in data.items():
        if (not isinstance(points, list) or len(points) != 4 or
            any(not isinstance(p, list) or len(p) != 2 or
                any(type(v) is not int or v < 0 for v in p) or
                (width is not None and (p[0] >= width or p[1] >= height)) for p in points)):
            raise ValueError('Each zone needs four valid corners inside the camera image.')
        polygon = np.array(points, dtype=np.int32)
        if not cv2.isContourConvex(polygon) or cv2.contourArea(polygon) == 0:
            raise ValueError('Each zone must be a convex shape with corners in order.')
        zones[name] = polygon
    return zones


def load_zones(path):
    path = Path(path)
    if not path.exists():
        return {}
    with path.open() as file:
        data = json.load(file)
        if isinstance(data, dict) and 'drink_zone' in data and 'bartender_zone' not in data:
            # A drink zone cannot identify staff; retain only the existing till.
            data = {'till_zone': data['till_zone']}
            points = data['till_zone']
            return {'till_zone': validate_zones({'till_zone': points, 'bartender_zone': points})['till_zone']}
        return validate_zones(data)


def save_zones(data, path, width=None, height=None):
    validate_zones(data, width, height)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as file:
            temp = file.name
            json.dump(data, file, indent=4)
        os.replace(temp, path)
    finally:
        if temp and os.path.exists(temp):
            os.unlink(temp)


class ZoneFile:
    def __init__(self, path):
        self.path = Path(path)
        self.version = object()

    def refresh(self):
        try:
            version = self.path.stat().st_mtime_ns
        except FileNotFoundError:
            version = None
        if version == self.version:
            return None
        zones = load_zones(self.path)
        self.version = version
        return zones
