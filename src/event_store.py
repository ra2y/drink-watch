from contextlib import closing
from pathlib import Path
import sqlite3

import pandas as pd
from database import get_connection


def insert_event(database_path, values):
    with closing(get_connection(database_path)) as connection, connection:
        cursor = connection.execute('''INSERT INTO events
            (timestamp, event_type, zone, track_id, duration, snapshot_path, clip_path, reviewed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', values)
        return cursor.lastrowid


def read_events(database_path):
    with closing(sqlite3.connect(Path(database_path).resolve().as_uri() + '?mode=ro', uri=True)) as connection:
        return pd.read_sql_query('SELECT * FROM events ORDER BY timestamp DESC, id DESC', connection)


def mark_reviewed(database_path, event_id):
    with closing(sqlite3.connect(Path(database_path).resolve().as_uri() + '?mode=rw', uri=True)) as connection, connection:
        connection.execute('UPDATE events SET reviewed = 1 WHERE id = ?', (int(event_id),))


def update_clip(database_path, event_id, clip_path):
    with closing(get_connection(database_path)) as connection, connection:
        connection.execute('UPDATE events SET clip_path = ? WHERE id = ?', (clip_path, event_id))
