from argparse import ArgumentParser

import cv2
import numpy as np
from zones import load_zones, save_zones

parser = ArgumentParser(description="Calibrate zones using a camera feed.")
parser.add_argument("--camera", type=int, default=1, help="OpenCV camera index (default: 1; use 0 for Continuity Camera)")
args = parser.parse_args()

cap = cv2.VideoCapture(args.camera)
if not cap.isOpened():
    parser.exit(1, f"DA CAM IS NOT ON! Camera Index: {args.camera}.\n")

# first 4 clicks is the till, next 4 are the bartender area.
zones = load_zones("config/zones.json")
points = [tuple(point) for name in ("till_zone", "bartender_zone")
          for point in zones.get(name, []).tolist()] if len(zones) == 2 else []
print("Click four till corners, then four bartender corners. U: undo, R: reset, S: save, Q: quit.")

def mouse_callback(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN and len(points) < 8:
        points.append((x,y))
    
cv2.namedWindow("Webcam")
cv2.setMouseCallback("Webcam", mouse_callback)

while True:
    ret, frame = cap.read()

    if not ret:
        print("Could not read from camera")
        break

    for point in points:
        cv2.circle(frame, point, 5, (0, 0, 255), -1)
    if len(points) >= 4:
        till_polygon_points = np.array(points[:4], dtype=np.int32)
        cv2.polylines(
            frame,
            [till_polygon_points],
            isClosed=True,
            color=(0,255,0),
            thickness=3
        )
    if len(points) >= 8:
        drink_polygon_points = np.array(points[4:], dtype=np.int32)
        cv2.polylines(
            frame,
            [drink_polygon_points],
            isClosed=True,
            color=(0,255,0),
            thickness=3
        )    
    cv2.imshow("Webcam", frame)

    key = cv2.waitKey(1) & 0xFF
    if key == ord("q"):
        break
    if key == ord("r"):
        points.clear()
    if key == ord("u") and points:
        points.pop()
    if key == ord("s"):
        try:
            save_zones({"till_zone": [list(p) for p in points[:4]],
                        "bartender_zone": [list(p) for p in points[4:8]]}, "config/zones.json", frame.shape[1], frame.shape[0])
            print("Zones saved.")
        except (OSError, ValueError) as error:
            print(f"Zones not saved: {error}")





cap.release()
cv2.destroyAllWindows()
