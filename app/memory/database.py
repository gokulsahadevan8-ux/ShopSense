
import sqlite3
from pathlib import Path


# Find the project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Define database location
DB_PATH = PROJECT_ROOT / "data" / "shopsense_memory.db"


# Create a database connection
def get_connection():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)

    connection.row_factory = sqlite3.Row

    return connection


# Create the four memory tables
def initialize_database():

    connection = get_connection()

    try:

        connection.executescript("""

            -- TABLE 1: Working Memory

            CREATE TABLE IF NOT EXISTS working_memory (

                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                approx_tokens INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP

            );


            -- TABLE 2: Episodic Memory

            CREATE TABLE IF NOT EXISTS episodic_memory (

                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                session_id TEXT,
                event_type TEXT NOT NULL,
                event_description TEXT NOT NULL,
                metadata_json TEXT DEFAULT '{}',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP

            );


            -- TABLE 3: Semantic Memory

            CREATE TABLE IF NOT EXISTS semantic_memory (

                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                fact_key TEXT NOT NULL,
                fact_value TEXT NOT NULL,
                confidence REAL DEFAULT 1.0,
                source_session_id TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP

            );


            -- TABLE 4: Procedural Memory

            CREATE TABLE IF NOT EXISTS procedural_memory (

                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scope_id TEXT NOT NULL DEFAULT 'shopsense',
                procedure_name TEXT NOT NULL,
                version INTEGER NOT NULL,
                description TEXT,
                steps_json TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,

                UNIQUE(scope_id, procedure_name, version)

            );


            -- Indexes for faster retrieval

            CREATE INDEX IF NOT EXISTS idx_working_user_session
            ON working_memory(user_id, session_id);

            CREATE INDEX IF NOT EXISTS idx_episodic_user
            ON episodic_memory(user_id);

            CREATE INDEX IF NOT EXISTS idx_semantic_user
            ON semantic_memory(user_id);

            CREATE UNIQUE INDEX IF NOT EXISTS idx_semantic_active_fact
            ON semantic_memory(user_id, fact_key)
            WHERE is_active = 1;

            CREATE INDEX IF NOT EXISTS idx_procedural_lookup
            ON procedural_memory(scope_id, procedure_name, is_active);

        """)

        connection.commit()

        print("All four memory tables created successfully!")

    finally:

        connection.close()


if __name__ == "__main__":

    initialize_database()

    print(f"Database location: {DB_PATH}")
