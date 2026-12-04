"""Conservative, session-only appearance matching for returning people."""
import cv2
import numpy as np


class PersonIdentities:
    def __init__(self):
        self.tracks = {}
        self.gallery = {}
        self.classes = {}
        self.uncertain = {}
        self.reported = set()
        self.next_id = 1
        self.frame_number = 0

    def update(self, frame, people):
        self.frame_number += 1
        active = {p['track_id'] for p in people}
        candidates = {identity for track, identity in self.tracks.items() if track not in active}
        used = {self.tracks[t] for t in active if t in self.tracks}
        for person in people:
            track = person['track_id']
            x1, y1, x2, y2 = map(int, person['bbox'])
            crop = frame[max(0, y1):min(frame.shape[0], y2), max(0, x1):min(frame.shape[1], x2)]
            feature = None
            if crop.size:
                hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
                feature = cv2.calcHist([hsv], [0, 1], None, [24, 16], [0, 180, 0, 256])
                cv2.normalize(feature, feature)
            identity = self.tracks.get(track)
            uncertain = False
            if identity is None:
                scores = sorted(((cv2.compareHist(feature, self.gallery[i], cv2.HISTCMP_BHATTACHARYYA), i)
                                 for i in candidates - used if feature is not None and i in self.gallery
                                 and self.classes.get(i) == person.get('class_id')))
                # shortcut: colour histograms cannot reliably distinguish similar clothes; upgrade to a trained ReID encoder after validation.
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
    """Candidate links remain uncertain because similar drinks can look identical."""
