from argparse import ArgumentParser

import cv2
import time
from rule_engine import ZoneRules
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
    wrist_x, wrist_y = wrist_pt

    for person in people:
        x1, y1, x2, y2 = person["bbox"]
        if x1 <= wrist_x <= x2 and y1 <= wrist_y <= y2:
            return person["track_id"]
    return None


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
    camera = cv2.VideoCapture(camera_index)

    if not camera.isOpened():
        camera.release()
        raise SystemExit(f"DA CAM IS NOT ON! Camera Index: {camera_index}.")

    reader = CameraReader(camera, stop_event, frame_callback, draw_detections)
    hand_landmarker = None
    try:
        reader.start()
        person_model = create_model()
        hand_landmarker = create_landmarker()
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
            timestamp = max(int(time.monotonic() * 1000), last_timestamp + 1)
            last_timestamp = timestamp
            hands = detect_hands(frame, hand_landmarker, timestamp)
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
                if owner_id is not None:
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
