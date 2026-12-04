import time
import cv2

DWELL_THRESHOLD = 3.0


def find_zone(point, zones):
    for zone_name, polygon in zones.items():
        if zone_name == "bartender_zone":
            continue
        result = cv2.pointPolygonTest(polygon, point, False)

        if result >= 0:
            return zone_name

    return None



class ZoneRules:
    def __init__(self):
        self.zones = {}
        self.reset()

    def set_zones(self, zones):
        self.zones = zones
        self.reset()

    def reset(self):
        self.entries = {}
        self.triggered = set()
        self.missing_hands = {}

    def retain(self, observed, observed_hands=None):
        for track_id in self.entries.keys() - observed:
            self.entries.pop(track_id)
            self.triggered.discard(track_id)
            self.missing_hands.pop(track_id, None)
        if observed_hands is not None:
            for track_id in observed_hands:
                self.missing_hands.pop(track_id, None)
            for track_id in list(self.entries.keys() - observed_hands):
                if track_id not in self.triggered:
                    self.entries.pop(track_id)
                else:
                    now = time.monotonic()
                    # shortcut: brief missing hands are detector flicker; calibrate on camera footage.
                    if now - self.missing_hands.setdefault(track_id, now) > 1:
                        self.entries.pop(track_id)
                        self.triggered.discard(track_id)
                        self.missing_hands.pop(track_id)

    def check_hands(self, track_id, points):
        point = next((point for point in points if find_zone(point, self.zones) is not None), points[0])
        return self.check(track_id, point)

    def check(self, track_id, fingertip_point):
        now = time.monotonic()
        zone_name = find_zone(fingertip_point, self.zones)
        if zone_name is None:
            self.entries.pop(track_id, None)
            self.triggered.discard(track_id)
            return None
        entry = self.entries.get(track_id)
        if entry is None or entry["zone"] != zone_name:
            self.entries[track_id] = {"zone": zone_name, "entered_at": now}
            self.triggered.discard(track_id)
            return None
        duration = now - entry["entered_at"]
        if duration >= DWELL_THRESHOLD and track_id not in self.triggered:
            self.triggered.add(track_id)
            return {"event_type": "zone_intrusion", "zone": zone_name,
                    "track_id": track_id, "duration": duration}
        return None
