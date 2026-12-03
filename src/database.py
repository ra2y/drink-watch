import sqlite3


def initialize_database(database_path):

    with sqlite3.connect(database_path) as connection:

        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                event_type TEXT NOT NULL,
                zone REAL,
                track_id INTEGER DEFAULT 0,
                confidence REAL,
                snapshot_path TEXT,
                clip_path TEXT,
                reviewed INTEGER DEFAULT 0
            )
        """)

        connection.commit()

def get_connection(database_path):
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    return connection

initialize_database("data/events.db")