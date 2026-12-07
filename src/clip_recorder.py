from collections import deque
from concurrent.futures import ThreadPoolExecutor
import threading


class ClipRecorder:
    """Capture a rolling window independently of the detection frame rate."""
    def __init__(self, save=None, start=None, database_path=None):
        self.database_path = database_path
        self.save = save if save is not None else self._save_event
        self.start = start if start is not None else self._start_event
        self.frames = deque()
        self.pending = []
        self.lock = threading.Lock()
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.jobs = []
        self.next_sample = None
        self.last_capture = None
        self.reserved = None

    def _start_event(self, event, frame):
        if self.database_path is None:
            return event.copy()
        from event_logger import log_event
        return {**event, 'id': log_event(event, frame, [], self.database_path)}

    def _save_event(self, event, frame, frames):
        if self.database_path is not None:
            from event_logger import attach_clip
            attach_clip(event['id'], frames, self.database_path, fps=20)

    def add_frame(self, frame, now):
        with self.lock:
            for job in self.jobs[:]:
                if job.done():
                    job.result()
                    self.jobs.remove(job)
            if self.last_capture is not None and now - self.last_capture > 1:
                for event, snapshot, _, images in self.pending:
                    self.jobs.append(self.executor.submit(self.save, event, snapshot, images))
                self.pending.clear()
                if self.reserved is not None:
                    self.reserved['ended'] = True
                self.frames.clear()
                self.next_sample = None
            self.last_capture = now
            if self.next_sample is None:
                self.next_sample = now
            if now + 1e-6 < self.next_sample:
                return
            image = frame.copy()
            while self.next_sample <= now + 1e-6:
                timestamp = self.next_sample
                self.next_sample += 0.2
                self.frames.append((timestamp, image))
                if self.reserved is not None and not self.reserved['ended'] and timestamp <= self.reserved['time'] + 5 + 1e-6:
                    self.reserved['frames'].append((timestamp, image))
                while self.frames and self.frames[0][0] < timestamp - 15 - 1e-6:
                    self.frames.popleft()
                remaining = []
                for event, snapshot, end, images in self.pending:
                    images.append(image)
                    if timestamp >= end - 1e-6:
                        self.jobs.append(self.executor.submit(self.save, event, snapshot, images))
                    else:
                        remaining.append((event, snapshot, end, images))
                self.pending = remaining

    def reserve(self, now):
        with self.lock:
            crossed_gap = bool(self.frames and self.frames[0][0] > now + 1e-6)
            self.reserved = {'time': now, 'ended': crossed_gap,
                             'frames': [] if crossed_gap else [(timestamp, image) for timestamp, image in self.frames
                                        if now - 10 - 1e-6 <= timestamp <= now + 5 + 1e-6]}

    def release(self):
        with self.lock:
            self.reserved = None

    def record(self, event, frame, now):
        with self.lock:
            reserved = self.reserved if self.reserved and self.reserved['time'] == now else None
            frames = reserved['frames'] if reserved else list(self.frames)
            crossed_gap = reserved['ended'] if reserved else bool(frames and frames[0][0] > now + 1e-6)
            images = [image for timestamp, image in frames if now - 10 - 1e-6 <= timestamp <= now + 5 + 1e-6]
            if crossed_gap and not reserved:
                images = []
            event = self.start(event, frame) if self.start else event.copy()
            if crossed_gap or (frames and frames[-1][0] >= now + 5 - 1e-6):
                self.jobs.append(self.executor.submit(self.save, event, frame.copy(), images))
            else:
                self.pending.append((event, frame.copy(), now + 5, images))

    def close(self):
        with self.lock:
            for event, snapshot, _, images in self.pending:
                self.jobs.append(self.executor.submit(self.save, event, snapshot, images))
            self.pending.clear()
        self.executor.shutdown(wait=True)
        for job in self.jobs:
            job.result()
