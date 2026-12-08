from contextlib import closing
from pathlib import Path
import sqlite3
from uuid import uuid4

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


def read_event(database_path, event_id):
    with closing(sqlite3.connect(Path(database_path).resolve().as_uri() + '?mode=ro', uri=True)) as connection:
        rows = pd.read_sql_query('SELECT * FROM events WHERE id = ?', connection, params=(event_id,))
    return None if rows.empty else rows.iloc[0]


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
        return connection.execute('UPDATE events SET clip_path = ? WHERE id = ?', (clip_path, event_id)).rowcount


def delete_events(database_path, event_id=None):
    data = Path(database_path).parent.resolve()

    def media_files(rows):
        files = set()
        for row in rows:
            for value in row:
                if not isinstance(value, str) or not value:
                    continue
                path = data.parent / value
                resolved = path.resolve()
                if (resolved.is_relative_to(data) and not path.is_symlink() and
                        resolved.suffix.lower() in {'.jpg', '.jpeg', '.png', '.mp4', '.mov', '.avi', '.webm', '.mkv'}):
                    files.add(resolved)
        return files

    uri = Path(database_path).resolve().as_uri() + '?mode=rw'
    connection = sqlite3.connect(uri, uri=True)
    staged = []
    try:
        connection.execute('BEGIN IMMEDIATE')
        where, params = ('', ()) if event_id is None else (' WHERE id = ?', (int(event_id),))
        select_media = 'SELECT snapshot_path, clip_path FROM events'
        paths = media_files(connection.execute(select_media + where, params))
        if event_id is None:
            for directory, pattern in ((data / 'snapshots', '*.jpg'), (data / 'clips', '*.mp4')):
                if not directory.is_symlink():
                    paths.update(path for path in directory.glob(pattern)
                                 if not path.name.startswith('.') and (path.is_file() or path.is_symlink()))
        elif paths:
            paths -= media_files(connection.execute(select_media + ' WHERE id != ?', params))

        for path in sorted(paths):
            temporary = path.with_name(f'.{path.name}.{uuid4().hex}.deleting')
            try:
                path.rename(temporary)
            except FileNotFoundError:
                continue
            staged.append((path, temporary))
        deleted = connection.execute('DELETE FROM events' + where, params).rowcount
        connection.commit()
    except BaseException as error:
        if connection.in_transaction:
            connection.rollback()
        restore_errors = []
        for original, temporary in reversed(staged):
            try:
                temporary.rename(original)
            except OSError as restore_error:
                restore_errors.append(f'{temporary}: {restore_error}')
        if restore_errors:
            raise OSError('Event deletion failed and media restoration is incomplete: ' + '; '.join(restore_errors)) from error
        raise
    finally:
        connection.close()

    cleanup_errors = []
    for _, temporary in staged:
        try:
            temporary.unlink()
        except OSError as error:
            cleanup_errors.append(f'{temporary}: {error}')
    if cleanup_errors:
        raise OSError('Event rows were deleted, but media cleanup is incomplete; staged file: ' + '; '.join(cleanup_errors))
    return deleted
