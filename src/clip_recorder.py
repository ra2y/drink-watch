from datetime import datetime
from pathlib import Path
from uuid import uuid4

import cv2
import imageio_ffmpeg
import subprocess

from event_store import insert_event, update_clip

snapshot_directory = Path('data/snapshots')
clip_directory = Path('data/clips')


def log_event(event, frame, recent_frames, database_path, fps=20):
    label = datetime.now().strftime('%Y%m%d_%H%M%S')
    event_name = f"{event['event_type']}_{label}_{uuid4().hex}"
    snapshot_directory.mkdir(parents=True, exist_ok=True)
    clip_directory.mkdir(parents=True, exist_ok=True)
    snapshot_file = snapshot_directory / (event_name + '.jpg')
    clip_file = clip_directory / (event_name + '.mp4')
    snapshot_path = None
    clip_path = None
    try:
        if cv2.imwrite(str(snapshot_file), frame):
            snapshot_path = snapshot_file
        else:
            snapshot_file.unlink(missing_ok=True)
            print('The image was not saved')

        if recent_frames:
            clip_path = encode_clip(clip_file, recent_frames, fps)

        event_id = insert_event(database_path, (
            label, event['event_type'], event['zone'], event['track_id'], event['duration'],
            str(snapshot_path) if snapshot_path else None,
            str(clip_path) if clip_path else None, 0,
        ))
    except Exception:
        for path in (snapshot_file, clip_file):
            path.unlink(missing_ok=True)
        raise
    print(f'Saved event {event_id}')
    return event_id


def encode_clip(clip_file, frames, fps):
    height, width = frames[0].shape[:2]
    try:
        result = subprocess.run(
            [imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error', '-y',
             '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{width}x{height}', '-r', str(fps),
             '-i', 'pipe:0', '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
             '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2', '-movflags', '+faststart', str(clip_file)],
            input=b''.join(image.tobytes() for image in frames), capture_output=True,
        )
        if result.returncode == 0:
            return clip_file
        print('The video could not be encoded')
    except (OSError, RuntimeError) as error:
        print(f'The video could not be encoded: {error}')
    clip_file.unlink(missing_ok=True)
    return None


def attach_clip(event_id, frames, database_path, fps=5):
    if not frames:
        return
    clip_directory.mkdir(parents=True, exist_ok=True)
    clip_file = clip_directory / f'event_{event_id}_{uuid4().hex}.mp4'
    clip = encode_clip(clip_file, frames, fps)
    if clip is not None:
        try:
            if not update_clip(database_path, event_id, str(clip)):
                clip.unlink(missing_ok=True)
        except Exception:
            clip.unlink(missing_ok=True)
            raise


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
        return {**event, 'id': log_event(event, frame, [], self.database_path)}

    def _save_event(self, event, frame, frames):
        if self.database_path is not None:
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
