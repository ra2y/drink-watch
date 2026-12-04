"""Face orientation as an approximate, camera-dependent attention signal."""
from pathlib import Path
from model_download import download_model

import cv2
import numpy as np
import mediapipe as mp

MODEL_PATH = Path('models/face_landmarker.task')
MODEL_URL = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'


def create_face_landmarker():
    if not MODEL_PATH.exists():
        download_model(MODEL_URL, MODEL_PATH)
    options = mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL_PATH)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_faces=20,
        output_facial_transformation_matrixes=True,
    )
    return mp.tasks.vision.FaceLandmarker.create_from_options(options)


def detect_faces(frame, landmarker, timestamp):
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    return landmarker.detect_for_video(image, timestamp)


def attention_for_drink(face, person, drink_point, frame_size, pose=None):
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
    pose_frontal = (pose is None or (np.asarray(pose).shape == (4, 4)
                    and np.isfinite(pose).all() and abs(pose[0, 2]) < 0.25
                    and abs(pose[1, 2]) < 0.35))
    if pose_frontal and abs(yaw) <= 0.12 and abs(target) <= 1.0 and drink_point[1] >= nose.y * height:
        return True
    return None


def assign_faces(faces, people, shape):
    height, width = shape[:2]
    assigned = {}
    for index, face in enumerate(faces.face_landmarks):
        point = (float(face[1].x * width), float(face[1].y * height))
        matches = [p['track_id'] for p in people if p.get('mask') is not None
                   and cv2.pointPolygonTest(p['mask'], point, False) >= 0]
        if len(matches) == 1 and matches[0] not in assigned:
            pose = faces.facial_transformation_matrixes[index] if index < len(faces.facial_transformation_matrixes) else None
            assigned[matches[0]] = (face, pose)
    return assigned
