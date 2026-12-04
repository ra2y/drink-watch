from datetime import datetime
from pathlib import Path
from uuid import uuid4

import cv2

from event_store import insert_event

snapshot_directory = Path('data/snapshots')
clip_directory = Path('data/clips')


def log_event(event, frame, recent_frames, database_path):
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
            height, width = recent_frames[0].shape[:2]
            writer = cv2.VideoWriter(str(clip_file), cv2.VideoWriter.fourcc(*'mp4v'), 20, (width, height))
            try:
                if writer.isOpened():
                    for image in recent_frames:
                        writer.write(image)
                    clip_path = clip_file
                else:
                    print('The video could not be opened for writing')
            finally:
                writer.release()
            if clip_path is None:
                clip_file.unlink(missing_ok=True)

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
