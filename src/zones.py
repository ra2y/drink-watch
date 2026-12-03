import json
import os
import tempfile
from pathlib import Path

import numpy as np

ZONE_FILE = Path(__file__).resolve().parents[1] / "config/zones.json"
ZONE_NAMES = ("till_zone", "drink_zone")


def load_zones(filename=ZONE_FILE):
    path = Path(filename)
    if not path.exists():
        return {}
    with path.open() as file:
        data = json.load(file)
    if set(data) != set(ZONE_NAMES):
        raise ValueError("Both till and drink zones are required.")
    zones = {}
    for name in ZONE_NAMES:
        points = data[name]
        if (not isinstance(points, list) or len(points) != 4 or
                any(not isinstance(point, list) or len(point) != 2 or
                    any(type(value) is not int or value < 0 for value in point)
                    for point in points)):
            raise ValueError(f"{name} must have four non-negative integer coordinates.")
        polygon = np.array(points, dtype=np.int32)
        import cv2
        if not cv2.isContourConvex(polygon) or cv2.contourArea(polygon) == 0:
            raise ValueError(f"{name} must be a non-empty convex quadrilateral with corners in order.")
        zones[name] = polygon
    return zones


def save_zones(data, filename=ZONE_FILE):
    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as file:
            temp = Path(file.name)
            json.dump(data, file, indent=4)
        load_zones(temp)
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
