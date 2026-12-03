from pathlib import Path

from datetime import datetime

import cv2

from database import get_connection


snapshot_directory = Path("data/clips")
snapshot_directory.mkdir(parents=True, exist_ok=True)

clip_directory = Path("data/snapshots")
clip_directory.mkdir(parents=True, exist_ok=True)

def log_event(event, frame, recent_frames, database_path):

    label = datetime.now().strftime("%Y%m%d_%H%M%S")

    # looks like till_intrusion_20261202103032
    event_name = event["event_type"] + "_" + label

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
        height, width = recent_frames[0][1].shape[:2]

        codec = cv2.VideoWriter.fourcc(*"mp4v")
        writer = cv2.VideoWriter(
            clip_path,
            codec,
            15,
            (width, height)
        )
        if writer.isOpened():
            try:
                frames = list(recent_frames)
                start_time = frames[0][0]
                last_interval = frames[-1][0] - frames[-2][0] if len(frames) > 1 else 1 / 15
                written = 0
                for index, (timestamp, image) in enumerate(frames):
                    end_time = frames[index + 1][0] if index + 1 < len(frames) else timestamp + last_interval
                    target = max(written, round((end_time - start_time) * 15))
                    for _ in range(target - written):
                        writer.write(image)
                    written = target
            finally:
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
            suspicious)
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
            None
        )
    )
    connection.commit()

    id = cursor.lastrowid
    print(f"Saved event {id}")

    connection.close()
