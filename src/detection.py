from ultralytics import YOLO
import torch

DEVICE = "mps" if torch.backends.mps.is_available() else None


def detect_objects(frame, model):
    # ensure tracking persists
    result = model.track(
        frame,
        persist=True,
        tracker="bytetrack.yaml",
        verbose=False,
        classes=[0, 39, 40, 41],
        device=DEVICE,
    )[0]
    objects = []
    masks = result.masks.xy if result.masks is not None else None

    # print each detected object's class, confidence, bounds, and tracking ID.
    if result.boxes is not None:
        for index, box in enumerate(result.boxes):
            class_id = int(box.cls)
            name = model.names[class_id]
            confidence = float(box.conf)
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            track_id = int(box.id) if box.id is not None else None
            # print(name, confidence, track_id, (x1, y1, x2, y2))
            objects.append(
                {"bbox": (x1, y1, x2, y2), "track_id": track_id, "class_id": class_id,
                 "name": name, "confidence": confidence,
                 "mask": masks[index] if masks is not None else None}
            )

    return objects


def synchronize_device():
    if torch.backends.mps.is_available():
        torch.mps.synchronize()
    elif torch.cuda.is_available():
        torch.cuda.synchronize()


def create_model():
    return YOLO("./models/yolo26n-seg.pt")
