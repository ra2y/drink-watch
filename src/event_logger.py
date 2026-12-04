from pathlib import Path

from datetime import datetime
from uuid import uuid4

import cv2

from database import get_connection


snapshot_directory = Path("data/clips")
snapshot_directory.mkdir(parents=True, exist_ok=True)

clip_directory = Path("data/snapshots")
clip_directory.mkdir(parents=True, exist_ok=True)

def log_event(event, frame, recent_frames, database_path):

    label = datetime.now().strftime("%Y%m%d_%H%M%S")

    # looks like till_intrusion_20261202103032
    event_name = event["event_type"] + "_" + label + "_" + uuid4().hex

    snapshot_path = snapshot_directory / (event_name + ".jpg")
    clip_path = clip_directory / (event_name + ".mp4")
    
    sucess = cv2.imwrite(str(snapshot_path), frame)

    if not sucess:
        print("The image was not saved")
        snapshot_path = None

    # need to add and save video to files
    # recent frames is a deque
    # only save clip if there are frames in deque
    if recent_frames:
        height, width = recent_frames[0].shape[:2]

        codec = cv2.VideoWriter.fourcc(*"mp4v")
        writer = cv2.VideoWriter(
            clip_path,
            codec,
            20,
            (width, height)
        )
        if writer.isOpened():
            for image in recent_frames:
                writer.write(image)

            writer.release()
        else:
            print("The video could not be opened for writing")
            clip_path = None
    else:
        clip_path = None

    connection = get_connection(database_path)
    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO events
            (timestamp, 
            event_type, 
            zone,
            track_id,
            duration,
            snapshot_path,
            clip_path,
            reviewed)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            label, 
            event['event_type'], 
            event['zone'], 
            event['track_id'], 
            event['duration'], 
            str(snapshot_path) if snapshot_path else None, 
            str(clip_path) if clip_path else None,
            0
        )
    )
    connection.commit()

    id = cursor.lastrowid
    print(f"Saved event {id}")

    connection.close()