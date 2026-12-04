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


class DrinkIdentities(PersonIdentities):
    """Keep returning drink tracks unknown until container identity is validated."""
    def __init__(self):
        super().__init__(encoder=lambda frame, boxes: [None] * len(boxes))
