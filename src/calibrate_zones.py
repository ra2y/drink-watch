from argparse import ArgumentParser

import cv2
import numpy as np

from zones import load_zones, save_zones


def main():
    parser = ArgumentParser(description="Calibrate zones using a camera feed.")
    parser.add_argument("--camera", type=int, default=1, help="OpenCV camera index (default: 1; use 0 for Continuity Camera)")
    args = parser.parse_args()
    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        parser.exit(1, f"DA CAM IS NOT ON! Camera Index: {args.camera}.\n")

    zones = load_zones()
    points = [tuple(point) for name in ("till_zone", "drink_zone") for point in zones.get(name, []).tolist()] if zones else []

    def mouse_callback(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and len(points) < 8:
            points.append((x, y))

    cv2.namedWindow("Webcam")
    cv2.setMouseCallback("Webcam", mouse_callback)
    print("Click four till corners, then four drink corners. U: undo, R: reset, S: save, Q: quit.")
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("Could not read from camera")
                break
            for point in points:
                cv2.circle(frame, point, 5, (0, 0, 255), -1)
            for start in (0, 4):
                if len(points) >= start + 4:
                    cv2.polylines(frame, [np.array(points[start:start + 4], dtype=np.int32)], True, (0, 255, 0), 3)
            cv2.imshow("Webcam", frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("u") and points:
                points.pop()
            if key == ord("r"):
                points.clear()
            if key == ord("s"):
                try:
                    save_zones({"till_zone": [list(p) for p in points[:4]], "drink_zone": [list(p) for p in points[4:8]]})
                    print("Zones saved.")
                except ValueError as error:
                    print(f"Zones not saved: {error}")
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
