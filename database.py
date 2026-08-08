import os
import sqlite3

# Check if we're running on Vercel (cloud) or locally
DATABASE_URL = os.getenv("DATABASE_URL")  # Neon/Postgres connection string

if DATABASE_URL:
    # ── Cloud mode: PostgreSQL (Neon / Vercel Postgres) ──────────────────────
    import psycopg2
    import psycopg2.extras

    def get_db():
        conn = psycopg2.connect(DATABASE_URL)
        return conn

    def init_db():
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS agents (
            id TEXT PRIMARY KEY,
            name TEXT,
            domain TEXT,
            created_at TIMESTAMP
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            id TEXT PRIMARY KEY,
            agent_id TEXT,
            text TEXT,
            rationale TEXT,
            sources TEXT,
            created_at TIMESTAMP
        )
        """)

        conn.commit()
        conn.close()

else:
    # ── Local mode: SQLite ────────────────────────────────────────────────────
    DB_PATH = os.path.join(os.path.dirname(__file__), "agents.db")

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
            created_at DATETIME
        )
        """)

        conn.commit()
        conn.close()
