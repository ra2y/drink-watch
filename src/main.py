from argparse import ArgumentParser

import cv2
import time
from rule_engine import ZoneRules
from drink_rules import DrinkRules
from identity import PersonIdentities, DrinkIdentities
from attention import create_face_landmarker, detect_faces, assign_faces, attention_for_drink
from observations import bartender, contacts
from zones import ZoneFile
from live_monitor import CameraReader
from event_logger import log_event
from collections import deque
from database import initialize_database
from pathlib import Path
from detection import create_model, detect_objects
from hand_tracking import create_landmarker, detect_hands, draw_hands



# Connects hand to people detected by YOLO #YOUONLYLIVEONCE!
def get_hand_owner(wrist_pt, people):
    matches = [person for person in people if person.get("mask") is not None
               and cv2.pointPolygonTest(person["mask"], wrist_pt, False) >= 0]
    return matches[0]["track_id"] if len(matches) == 1 else None



def draw_detections(frame, objects, hands):
    for obj in objects:
        x1, y1, x2, y2 = map(int, obj["bbox"])
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 220, 255), 2)
        label = f"{obj['name']} {obj['confidence']:.2f}"
        if obj["track_id"] is not None:
            label += f" #{obj['track_id']}"
        cv2.putText(frame, label, (x1, max(20, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 255), 2)
    draw_hands(frame, hands)


def main(camera_index=1, frame_callback=None, stop_event=None):
    db_directory = Path("data/events.db")

    db_directory.parent.mkdir(parents=True, exist_ok=True)
    initialize_database(db_directory)

    zone_file = ZoneFile("config/zones.json")
    rules = ZoneRules()
    rules.set_zones(zone_file.refresh())
    drink_rules = DrinkRules()
    identities = PersonIdentities()
    drink_identities = DrinkIdentities()
    unknown_contacts = set()
    reset_drinks = set()
    camera = cv2.VideoCapture(camera_index)

    if not camera.isOpened():
        camera.release()
        raise SystemExit(f"DA CAM IS NOT ON! Camera Index: {camera_index}.")

    reader = CameraReader(camera, stop_event, frame_callback, draw_detections)
    hand_landmarker = None
    face_landmarker = None
    try:
        reader.start()
        person_model = create_model()
        hand_landmarker = create_landmarker()
        face_landmarker = create_face_landmarker()
        last_timestamp = 0

        frame_buffer = deque(maxlen=30)  # 30 frames

        while stop_event is None or not stop_event.is_set():
            zones = zone_file.refresh()
            if zones is not None:
                rules.set_zones(zones)
            frame = reader.next_frame()
            if frame is None:
                if reader.stopped.is_set():
                    break
                continue

            # add frame to deque
            frame_buffer.append(frame.copy())

            frame_height, frame_width = frame.shape[:2]

            objects, annotated_frame = detect_objects(frame, person_model)
            people = [
                obj
                for obj in objects
                if obj["class_id"] == 0 and obj["track_id"] is not None
            ]
            identities.update(frame, people)
            drinks = [obj for obj in objects if obj["class_id"] in (39, 40, 41) and obj["track_id"] is not None]
            drink_identities.update(frame, drinks)
            bartender_ids = {p["track_id"] for p in people if bartender(p, rules.zones.get("bartender_zone"))}
            hand_points = []
            timestamp = max(int(time.monotonic() * 1000), last_timestamp + 1)
            last_timestamp = timestamp
            hands = detect_hands(frame, hand_landmarker, timestamp)
            faces = assign_faces(detect_faces(frame, face_landmarker, timestamp), people, frame.shape)
            reader.update_detections(objects, hands)
            frame = annotated_frame
            draw_hands(frame, hands)

            for hand in hands.hand_landmarks:
                # normalize wrist coords
                wrist_x = int(hand[0].x * frame_width)
                wrist_y = int(hand[0].y * frame_height)

                # normalize fingertip coords
                finger_x = int(hand[8].x * frame_width)
                finger_y = int(hand[8].y * frame_height)

                owner_id = get_hand_owner((wrist_x, wrist_y), people)
                points = [(int(hand[i].x * frame_width), int(hand[i].y * frame_height)) for i in (4, 8, 12, 16, 20)]
                hand_points.append((owner_id, points))
                if owner_id is not None and owner_id not in bartender_ids:
                    event = rules.check(
                        track_id=owner_id, fingertip_point=(finger_x, finger_y)
                    )
                    if event is not None:
                        print("EVENT:", event)
                        log_event(event, frame, frame_buffer, "data/events.db")

                    cv2.putText(
                        frame,
                        f"Person {owner_id}",
                        (finger_x, finger_y - 20),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (0, 255, 0),
                        2,
                    )

                cv2.circle(frame, (finger_x, finger_y), 6, (0, 0, 255), -1)

            drink_contacts = contacts(hand_points, drinks)
            visible = {p['track_id'] for p in people}
            for drink in drinks:
                drink_id = drink['track_id']
                touching = drink_contacts.get(drink_id, set())
                unknown_contact = None in touching or any(p['track_id'] in touching and p.get('identity_uncertain') for p in people)
                touching.discard(None)
                touching -= {p['track_id'] for p in people if p.get('identity_uncertain')}
                x1, y1, x2, y2 = drink['bbox']
                point = ((x1 + x2) / 2, (y1 + y2) / 2)
                attention = {p['track_id']: attention_for_drink(faces.get(p['track_id']), p, point, frame.shape[:2]) for p in people}
                if drink.get('identity_uncertain') and drink_id not in unknown_contacts:
                    event_types = ['drink_identity_unknown']
                    unknown_contacts.add(drink_id)
                else:
                    event_types = []
                # Never inherit ownership from a visually ambiguous match.
                if drink.get('identity_uncertain') and drink_id not in reset_drinks:
                    drink_rules.drinks.pop(drink_id, None)
                    reset_drinks.add(drink_id)
                event_types.extend(drink_rules.update(drink_id, touching, bartender_ids, attention, visible))
                if unknown_contact and drink_id not in unknown_contacts:
                    event_types.append('contact_unknown')
                    unknown_contacts.add(drink_id)
                elif not unknown_contact and not drink.get('identity_uncertain'):
                    unknown_contacts.discard(drink_id)
                for event_type in set(event_types):
                    event = {'event_type': event_type, 'zone': f'drink_{drink_id}',
                             'track_id': next(iter(touching)) if len(touching) == 1 else 0, 'duration': 0.0}
                    log_event(event, frame, frame_buffer, "data/events.db")

            # Draw the configured zones
            for zone_name, polygon in rules.zones.items():
                cv2.polylines(frame, [polygon], True, (255, 0, 0), 2)

                x, y = polygon[0]
                cv2.putText(
                    frame,
                    zone_name,
                    (x, y - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 0, 0),
                    2,
                )

            if frame_callback is None:
                cv2.imshow("Bar Surveillance", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    finally:
        try:
            if hand_landmarker is not None:
                hand_landmarker.close()
            if face_landmarker is not None:
                face_landmarker.close()
        finally:
            reader.close()
            camera.release()
            if frame_callback is None:
                cv2.destroyAllWindows()



if __name__ == "__main__":
    parser = ArgumentParser(description="Monitor calibrated zones.")
    parser.add_argument(
        "--camera",
        type=int,
        default=1,
        help="OpenCV camera index (default: 1; use 0 for Continuity Camera)",
    )
    main(parser.parse_args().camera)
