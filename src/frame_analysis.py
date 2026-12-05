"""Run one frame through detection, rules, event buffering, and drawing."""
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

from attention import assign_faces, attention_for_drink, detect_faces
from detection import detect_objects, synchronize_device
from drink_rules import DrinkRules
from hand_tracking import detect_hands, draw_hands
from identity import DrinkIdentities, PersonIdentities
from observations import bartender, contacts
from preview_state import drink_overlay, person_color
from rule_engine import ZoneRules


PROFILE_WARMUP_FRAMES = 3
PROFILE_STAGES = ('zones', 'objects', 'identity', 'landmarks', 'face_assignment',
                  'rules', 'drawing', 'recording')


def get_hand_owner(wrist_pt, people):
    matches = [person for person in people if person.get("mask") is not None
               and cv2.pointPolygonTest(person["mask"], wrist_pt, False) >= 0]
    return matches[0]["track_id"] if len(matches) == 1 else None


def draw_detections(frame, objects, hands):
    overlay = frame.copy()
    for obj in objects:
        mask = obj.get("mask")
        if mask is not None and len(mask) >= 3:
            color = obj.get("color", (0, 220, 255))
            cv2.fillPoly(overlay, [np.asarray(mask, dtype=np.int32)], color)
    cv2.addWeighted(overlay, 0.35, frame, 0.65, 0, dst=frame)
    for obj in objects:
        x1, y1, _, _ = map(int, obj["bbox"])
        label = f"{obj['name']} {obj['confidence']:.2f}"
        if obj["track_id"] is not None:
            label += f" #{obj['track_id']}"
        if obj.get("status"):
            label += f" {obj['status']}"
        cv2.putText(frame, label, (x1, max(20, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 255), 2)
    draw_hands(frame, hands)


class FrameAnalyzer:
    def __init__(self, zone_file, person_model, hand_landmarker, face_landmarker, recorder):
        # Avoid oversubscribing CPU threads while landmarks run on a worker.
        cv2.setNumThreads(1)
        self.zone_file = zone_file
        self.person_model = person_model
        self.hand_landmarker = hand_landmarker
        self.face_landmarker = face_landmarker
        self.recorder = recorder
        self.rules = ZoneRules()
        self.drink_rules = DrinkRules()
        self.identities = PersonIdentities()
        self.drink_identities = DrinkIdentities()
        self.unknown_contacts = set()
        self.last_timestamp = 0
        self.landmark_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix='landmarks')
        zones = self.zone_file.refresh()
        if zones is not None:
            self.rules.set_zones(zones)

    def _detect_landmarks(self, frame, timestamp):
        started = time.perf_counter()
        hands = detect_hands(frame, self.hand_landmarker, timestamp)
        faces = detect_faces(frame, self.face_landmarker, timestamp)
        return hands, faces, (time.perf_counter() - started) * 1000

    def process(self, frame, captured_at):
        timings = {}
        total_started = time.perf_counter()

        started = time.perf_counter()
        zones = self.zone_file.refresh()
        if zones is not None:
            self.rules.set_zones(zones)
        timings['zones'] = (time.perf_counter() - started) * 1000

        recording_started = time.perf_counter()
        self.recorder.reserve(captured_at)
        reserve_ms = (time.perf_counter() - recording_started) * 1000
        frame_height, frame_width = frame.shape[:2]

        timestamp = max(int(time.monotonic() * 1000), self.last_timestamp + 1)
        self.last_timestamp = timestamp
        landmark_future = self.landmark_worker.submit(self._detect_landmarks, frame, timestamp)

        started = time.perf_counter()
        objects = detect_objects(frame, self.person_model)
        synchronize_device()
        timings['objects'] = (time.perf_counter() - started) * 1000

        started = time.perf_counter()
        people = [obj for obj in objects if obj["class_id"] == 0 and obj["track_id"] is not None]
        self.identities.update(frame, people)
        drinks = [obj for obj in objects if obj["class_id"] in (39, 40, 41) and obj["track_id"] is not None]
        self.drink_identities.update(frame, drinks)
        bartender_ids = {p["track_id"] for p in people
                         if bartender(p, self.rules.zones.get("bartender_zone"))}
        timings['identity'] = (time.perf_counter() - started) * 1000

        hands, detected_faces, timings['landmarks'] = landmark_future.result()
        started = time.perf_counter()
        faces = assign_faces(detected_faces, people, frame.shape)
        timings['face_assignment'] = (time.perf_counter() - started) * 1000

        started = time.perf_counter()
        events = []
        for drink in drinks:
            drink['status'] = 'ID unknown' if drink.get('identity_uncertain') else ''
        for person_id in self.identities.unreviewed_uncertain(people):
            events.append({'event_type': 'identity_unknown', 'zone': f'person_{person_id}',
                           'track_id': person_id, 'duration': 0.0})
        for face, pose in faces.values():
            for index in (1, 33, 263):
                cv2.circle(frame, (int(face[index].x * frame_width), int(face[index].y * frame_height)),
                           3, (255, 255, 0), -1)

        hand_points = []
        zone_hands = {}
        for hand in hands.hand_landmarks:
            wrist_x = int(hand[0].x * frame_width)
            wrist_y = int(hand[0].y * frame_height)
            finger_x = int(hand[8].x * frame_width)
            finger_y = int(hand[8].y * frame_height)
            owner_id = get_hand_owner((wrist_x, wrist_y), people)
            points = [(int(hand[i].x * frame_width), int(hand[i].y * frame_height))
                      for i in (4, 8, 12, 16, 20)]
            hand_points.append((owner_id, points))
            if owner_id is not None and owner_id not in bartender_ids:
                zone_hands.setdefault(owner_id, []).append((finger_x, finger_y))
                cv2.putText(frame, f"Person {owner_id}", (finger_x, finger_y - 20),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            cv2.circle(frame, (finger_x, finger_y), 6, (0, 0, 255), -1)

        for person_id, points in zone_hands.items():
            event = self.rules.check_hands(person_id, points)
            if event is not None:
                events.append(event)
        self.rules.retain({p['track_id'] for p in people if p['track_id'] not in bartender_ids},
                          set(zone_hands))
        drink_contacts = contacts(hand_points, drinks)
        visible = {p['track_id'] for p in people}
        for drink in drinks:
            drink_id = drink['track_id']
            touching = drink_contacts.get(drink_id, set())
            uncertain_people = {p['track_id'] for p in people if p.get('identity_uncertain')}
            unknown_contact = None in touching or bool(touching & uncertain_people)
            touching.discard(None)
            touching -= uncertain_people
            x1, y1, x2, y2 = drink['bbox']
            point = ((x1 + x2) / 2, (y1 + y2) / 2)
            attention = {
                p['track_id']: attention_for_drink(
                    faces[p['track_id']][0], p, point, frame.shape[:2], faces[p['track_id']][1]
                ) if p['track_id'] in faces and faces[p['track_id']][1] is not None else None
                for p in people
            }
            event_types = []
            if drink.get('identity_uncertain') and drink.get('identity_new_track'):
                event_types.append('drink_identity_unknown')
                self.drink_rules.drinks.pop(drink_id, None)
            event_types.extend(self.drink_rules.update(
                drink_id, touching, bartender_ids, attention, visible, uncertain_people, unknown_contact))
            if unknown_contact and drink_id not in self.unknown_contacts:
                event_types.append('contact_unknown')
                self.unknown_contacts.add(drink_id)
            elif not unknown_contact:
                self.unknown_contacts.discard(drink_id)
            drink_state = self.drink_rules.drinks[drink_id]
            owner = drink_state['owner']
            label = drink_overlay(owner, attention.get(owner), drink_state['alerts'],
                                  drink.get('identity_uncertain'), unknown_contact)
            cv2.putText(frame, label, (int(x1), min(frame_height - 5, int(y2) + 18)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 220, 255), 1)
            for event_type in set(event_types):
                events.append({'event_type': event_type, 'zone': f'drink_{drink_id}',
                               'track_id': next(iter(touching)) if len(touching) == 1 else 0,
                               'duration': 0.0})

        for drink_id in self.drink_rules.missing({drink['track_id'] for drink in drinks}):
            events.append({'event_type': 'ownership_unknown', 'zone': f'drink_{drink_id}',
                           'track_id': 0, 'duration': 0.0})

        suspicious_ids = set(self.rules.triggered)
        for state in self.drink_rules.drinks.values():
            suspicious_ids.update(person for person, alert in state['alerts'].items()
                                  if alert == 'suspicious_contact')
        for person in (obj for obj in objects if obj["class_id"] == 0):
            person_id = person['track_id']
            suspicious = person_id in suspicious_ids and person_id not in bartender_ids
            person['color'] = person_color(person_id in bartender_ids, suspicious)
            labels = []
            if person_id in bartender_ids:
                labels.append('bartender')
            if person.get('identity_uncertain'):
                labels.append('ID unknown')
            if suspicious:
                labels.append('suspicious')
            person['status'] = ' '.join(labels)
        timings['rules'] = (time.perf_counter() - started) * 1000

        started = time.perf_counter()
        draw_detections(frame, objects, hands)
        for zone_name, polygon in self.rules.zones.items():
            cv2.polylines(frame, [polygon], True, (255, 0, 0), 2)
            x, y = polygon[0]
            cv2.putText(frame, zone_name, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX,
                        0.6, (255, 0, 0), 2)
        timings['drawing'] = (time.perf_counter() - started) * 1000

        started = time.perf_counter()
        self.recorder.add_frame(frame, captured_at)
        for event in events:
            self.recorder.record(event, frame, captured_at)
        self.recorder.release()
        timings['recording'] = reserve_ms + (time.perf_counter() - started) * 1000
        timings['total'] = (time.perf_counter() - total_started) * 1000
        return frame, timings

    def close(self):
        self.landmark_worker.shutdown(wait=True)


def format_profile_summary(samples, device):
    if not samples:
        return None
    totals = [sample['total'] for sample in samples]
    mean_total = statistics.fmean(totals)
    stages = ' '.join(f"{stage}={statistics.fmean(sample[stage] for sample in samples):.1f}"
                      for stage in PROFILE_STAGES)
    p95 = float(np.percentile(totals, 95))
    return (f"[profile] device={device or 'auto'} frames={len(samples)} "
            f"analysis_fps={1000 / mean_total:.1f} mean={mean_total:.1f}ms p95={p95:.1f}ms "
            f"stage_work_ms (overlap possible): {stages}")
