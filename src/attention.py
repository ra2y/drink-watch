"""Face orientation as an approximate, camera-dependent attention signal."""
from pathlib import Path
import urllib.request
import tempfile
import os

import cv2
import mediapipe as mp

MODEL_PATH = Path('models/face_landmarker.task')
MODEL_URL = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'


def create_face_landmarker():
    if not MODEL_PATH.exists():
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=MODEL_PATH.parent, delete=False) as file:
                temp = file.name
            urllib.request.urlretrieve(MODEL_URL, temp)
            os.replace(temp, MODEL_PATH)
        finally:
            if temp and os.path.exists(temp):
                os.unlink(temp)
    options = mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL_PATH)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_faces=20,
    )
    return mp.tasks.vision.FaceLandmarker.create_from_options(options)


def detect_faces(frame, landmarker, timestamp):
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    return landmarker.detect_for_video(image, timestamp).face_landmarks


def attention_for_drink(face, person, drink_point, frame_size):
    if face is None or len(face) < 264:
        return None
    height, width = frame_size
    left, right, nose = face[33], face[263], face[1]
    eye_width = abs(right.x - left.x)
    if eye_width * width < 12:
        return None
    center = (left.x + right.x) / 2
    yaw = (nose.x - center) / eye_width
    target = (drink_point[0] / width - center) / eye_width
    if abs(yaw) >= 0.25 and yaw * target < 0:
        return False
    # shortcut: frontal head direction is a coarse proxy, not gaze; calibrate on camera footage before relying on it.
    if abs(yaw) <= 0.12 and abs(target) <= 1.0 and drink_point[1] >= nose.y * height:
        return True
    return None


def assign_faces(faces, people, shape):
    height, width = shape[:2]
    assigned = {}
    for face in faces:
        point = (float(face[1].x * width), float(face[1].y * height))
        matches = [p['track_id'] for p in people if p.get('mask') is not None
                   and cv2.pointPolygonTest(p['mask'], point, False) >= 0]
        if len(matches) == 1 and matches[0] not in assigned:
            assigned[matches[0]] = face
    return assigned
