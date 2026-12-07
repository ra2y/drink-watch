import sqlite3
from contextlib import closing


def initialize_database(database_path):

    with closing(sqlite3.connect(database_path)) as connection, connection:

        cursor = connection.cursor()
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                event_type TEXT NOT NULL,
                zone REAL,
                track_id INTEGER DEFAULT 0,
                duration REAL,
                snapshot_path TEXT,
                clip_path TEXT,
                reviewed INTEGER DEFAULT 0,
                suspicious INTEGER
            )
        """)

        columns = {row[1] for row in cursor.execute("PRAGMA table_info(events)")}
        if "reviewed" not in columns:
            cursor.execute("ALTER TABLE events ADD COLUMN reviewed INTEGER DEFAULT 0")
            if "suspicious" in columns:
                cursor.execute("UPDATE events SET reviewed = 1 WHERE suspicious IS NOT NULL")
        if "suspicious" not in columns:
            cursor.execute("ALTER TABLE events ADD COLUMN suspicious INTEGER")

        connection.commit()

def get_connection(database_path):
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    return connection
