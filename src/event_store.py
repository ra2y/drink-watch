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


def _filters(event_type=None, start_date=None, end_date=None):
    clauses, values = [], []
    if event_type is not None:
        clauses.append('event_type = ?')
        values.append(event_type)
    if start_date is not None:
        clauses.append('timestamp >= ?')
        values.append(start_date.strftime('%Y%m%d') + '_000000')
    if end_date is not None:
        clauses.append('timestamp <= ?')
        values.append(end_date.strftime('%Y%m%d') + '_235959')
    return (' WHERE ' + ' AND '.join(clauses) if clauses else ''), values


def read_events(database_path, event_type=None, start_date=None, end_date=None, limit=None, offset=0):
    where, values = _filters(event_type, start_date, end_date)
    paging = ' LIMIT ? OFFSET ?' if limit is not None else ''
    if limit is not None:
        values.extend((limit, offset))
    with closing(sqlite3.connect(Path(database_path).resolve().as_uri() + '?mode=ro', uri=True)) as connection:
        return pd.read_sql_query('SELECT * FROM events' + where +
                                 ' ORDER BY timestamp DESC, id DESC' + paging,
                                 connection, params=values)


def event_summary(database_path):
    with closing(sqlite3.connect(Path(database_path).resolve().as_uri() + '?mode=ro', uri=True)) as connection:
        return connection.execute('SELECT COUNT(*), COALESCE(SUM(suspicious IS NULL), 0) FROM events').fetchone()


def count_events(database_path, event_type=None, start_date=None, end_date=None):
    where, values = _filters(event_type, start_date, end_date)
    with closing(sqlite3.connect(Path(database_path).resolve().as_uri() + '?mode=ro', uri=True)) as connection:
        return connection.execute('SELECT COUNT(*) FROM events' + where, values).fetchone()[0]


def event_types(database_path):
    with closing(sqlite3.connect(Path(database_path).resolve().as_uri() + '?mode=ro', uri=True)) as connection:
        return [row[0] for row in connection.execute('SELECT DISTINCT event_type FROM events ORDER BY event_type')]


def mark_reviewed(database_path, event_id, suspicious):
    with closing(sqlite3.connect(Path(database_path).resolve().as_uri() + '?mode=rw', uri=True)) as connection, connection:
        connection.execute('UPDATE events SET reviewed = 1, suspicious = ? WHERE id = ?',
                           (int(bool(suspicious)), int(event_id)))


def update_clip(database_path, event_id, clip_path):
    with closing(get_connection(database_path)) as connection, connection:
        connection.execute('UPDATE events SET clip_path = ? WHERE id = ?', (clip_path, event_id))
