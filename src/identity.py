"""Conservative, session-only appearance matching for returning people."""
import numpy as np


class PersonIdentities:
    def __init__(self, encoder=None):
        self.encoder = encoder
        self.tracks = {}
        self.gallery = {}
        self.classes = {}
        self.uncertain = {}
        self.reported = set()
        self.next_id = 1
        self.frame_number = 0

    def update(self, frame, people):
        self.frame_number += 1
        if people and self.encoder is None:
            from ultralytics.trackers.utils.reid import ReID
            self.encoder = ReID('models/yolo26n-reid.onnx')
        boxes = np.array([[(p['bbox'][0] + p['bbox'][2]) / 2,
                           (p['bbox'][1] + p['bbox'][3]) / 2,
                           p['bbox'][2] - p['bbox'][0], p['bbox'][3] - p['bbox'][1]]
                          for p in people], dtype=np.float32)
        features = self.encoder(frame, boxes) if people else []
        active = {p['track_id'] for p in people}
        candidates = {identity for track, identity in self.tracks.items() if track not in active}
        used = {self.tracks[t] for t in active if t in self.tracks}
        for person, feature in zip(people, features):
            track = person['track_id']
            if feature is not None:
                feature = np.asarray(feature, dtype=np.float32).reshape(-1)
                norm = np.linalg.norm(feature)
                feature = feature / norm if norm > 1e-12 else None
            identity = self.tracks.get(track)
            person['identity_new_track'] = identity is None
            uncertain = False
            if identity is None:
                scores = sorted(((1.0 - float(np.dot(feature, self.gallery[i])), i)
                                 for i in candidates - used if feature is not None and i in self.gallery
                                 and self.classes.get(i) == person.get('class_id')))
                # shortcut: embedding thresholds are uncalibrated; validate on representative footage.
                if scores and scores[0][0] < 0.18 and (len(scores) == 1 or scores[1][0] - scores[0][0] > 0.15):
                    identity = scores[0][1]
                    uncertain = True
                else:
                    identity = self.next_id
                    self.next_id += 1
                    uncertain = bool(candidates)
                self.tracks[track] = identity
                self.uncertain[track] = uncertain
            uncertain = self.uncertain.get(track, False)
            used.add(identity)
            if feature is not None:
                self.gallery[identity] = feature
                self.classes[identity] = person.get('class_id')
            person['track_id'] = identity
            person['identity_uncertain'] = uncertain

    def unreviewed_uncertain(self, people):
        fresh = []
        for person in people:
            identity = person['track_id']
            if person.get('identity_uncertain') and identity not in self.reported:
                self.reported.add(identity)
                fresh.append(identity)
        return fresh


def create_drink_encoder():
    from ultralytics import YOLO
    return YOLO('models/yolo26n-seg.pt')


class DrinkIdentities(PersonIdentities):
    """Use object-model features for candidate links, never confirmed ownership."""
    def update(self, frame, drinks):
        if drinks and self.encoder is None:
            model = create_drink_encoder()

            def encode(image, boxes):
                crops, indices = [], []
                height, width = image.shape[:2]
                for index, (cx, cy, w, h) in enumerate(boxes):
                    x1, y1 = max(0, int(cx - w / 2)), max(0, int(cy - h / 2))
                    x2, y2 = min(width, int(cx + w / 2)), min(height, int(cy + h / 2))
                    if x2 > x1 and y2 > y1:
                        crops.append(image[y1:y2, x1:x2])
                        indices.append(index)
                features = [None] * len(boxes)
                if crops:
                    for index, feature in zip(indices, model.embed(crops, imgsz=128, verbose=False)):
                        features[index] = feature.detach().cpu().numpy()
                return features

            self.encoder = encode
        super().update(frame, drinks)
