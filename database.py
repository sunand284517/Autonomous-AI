import sqlite3
import os

DB_PATH = os.getenv("DB_PATH", "agents.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS agents (
        id TEXT PRIMARY KEY,
        name TEXT,
        domain TEXT,
        created_at DATETIME
    )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS posts (
        id TEXT PRIMARY KEY,
        agent_id TEXT,
        text TEXT,
        rationale TEXT,
        sources TEXT,
        created_at DATETIME,
        FOREIGN KEY (agent_id) REFERENCES agents(id)
    )
    """)
    
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
