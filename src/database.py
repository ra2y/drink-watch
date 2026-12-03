import sqlite3


def initialize_database(database_path):

    with sqlite3.connect(database_path) as connection:

        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.cursor()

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
                suspicious TINYINT NULL CHECK (suspicious IN (0, 1))

            )
        """)

        columns = {row[1] for row in cursor.execute("PRAGMA table_info(events)")}
        if "suspicious" not in columns:
            cursor.execute("ALTER TABLE events ADD COLUMN suspicious INTEGER CHECK (suspicious IN (0, 1))")

        connection.commit()

def get_connection(database_path):
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    return connection
