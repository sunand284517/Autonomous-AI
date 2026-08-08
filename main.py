import asyncio
import os
import uuid
from datetime import datetime, timezone
import json
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from dotenv import load_dotenv

from database import init_db, get_db
from models import InitRequest, InitResponse, FeedResponse, Post
from agent import run_agent_cycle

load_dotenv()

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def root():
    return FileResponse("static/index.html")

# Whether we are running on Vercel (no persistent background loops)
IS_VERCEL = bool(os.getenv("VERCEL"))

# Interval in seconds for the local agent loop
LOOP_INTERVAL = int(os.getenv("AGENT_LOOP_INTERVAL_SECONDS", 900))

async def background_agent_loop():
    """Only used locally. Vercel uses the /api/agent/cron endpoint instead."""
    while True:
        try:
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM agents")
            agents = cursor.fetchall()
            conn.close()

            for agent_row in agents:
                agent_id = agent_row["id"] if isinstance(agent_row, dict) else agent_row[0]
                await asyncio.to_thread(run_agent_cycle, agent_id)
        except Exception as e:
            print(f"Error in background loop: {e}")

        await asyncio.sleep(LOOP_INTERVAL)

@app.on_event("startup")
async def startup_event():
    init_db()
    if not IS_VERCEL:
        asyncio.create_task(background_agent_loop())
        print(f"Started background agent loop (interval: {LOOP_INTERVAL}s)")
    else:
        print("Running on Vercel — background loop disabled. Using cron instead.")

# ── Vercel Cron Job Endpoint ─────────────────────────────────────────────────
@app.post("/api/agent/cron")
async def run_cron(request: Request):
    """
    Called by Vercel Cron every N minutes.
    Runs one agent cycle for all initialized agents.
    """
    # Basic auth check — Vercel sends CRON_SECRET in the Authorization header
    cron_secret = os.getenv("CRON_SECRET")
    if cron_secret:
        auth = request.headers.get("authorization", "")
        if auth != f"Bearer {cron_secret}":
            raise HTTPException(status_code=401, detail="Unauthorized")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM agents")
    agents = cursor.fetchall()
    conn.close()

    triggered = []
    for agent_row in agents:
        agent_id = agent_row["id"] if hasattr(agent_row, "keys") else agent_row[0]
        await asyncio.to_thread(run_agent_cycle, agent_id)
        triggered.append(agent_id)

    return {"status": "ok", "agents_run": triggered}

# ── API Endpoints ─────────────────────────────────────────────────────────────
@app.post("/api/agent/init", response_model=InitResponse)
async def init_agent(req: InitRequest):
    agent_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    conn = get_db()
    cursor = conn.cursor()

    DATABASE_URL = os.getenv("DATABASE_URL")
    if DATABASE_URL:
        # PostgreSQL uses %s placeholders
        cursor.execute(
            "INSERT INTO agents (id, name, domain, created_at) VALUES (%s, %s, %s, %s)",
            (agent_id, req.persona.name, req.persona.domain, created_at)
        )
    else:
        # SQLite uses ? placeholders
        cursor.execute(
            "INSERT INTO agents (id, name, domain, created_at) VALUES (?, ?, ?, ?)",
            (agent_id, req.persona.name, req.persona.domain, created_at)
        )

    conn.commit()
    conn.close()

    # Trigger the first cycle
    if IS_VERCEL:
        # Vercel kills background tasks when the response returns, so we must await it
        await asyncio.to_thread(run_agent_cycle, agent_id)
    else:
        # Locally, we can use background tasks
        asyncio.create_task(asyncio.to_thread(run_agent_cycle, agent_id))

    return InitResponse(agentId=agent_id)

@app.get("/api/agent/feed", response_model=FeedResponse)
async def get_feed(agentId: str):
    conn = get_db()
    cursor = conn.cursor()

    DATABASE_URL = os.getenv("DATABASE_URL")
    if DATABASE_URL:
        cursor.execute("SELECT id FROM agents WHERE id = %s", (agentId,))
        agent = cursor.fetchone()
        if not agent:
            conn.close()
            raise HTTPException(status_code=404, detail="Agent not found")

        cursor.execute(
            "SELECT id, text, rationale, sources, created_at FROM posts WHERE agent_id = %s ORDER BY created_at DESC",
            (agentId,)
        )
    else:
        cursor.execute("SELECT id FROM agents WHERE id = ?", (agentId,))
        if not cursor.fetchone():
            conn.close()
            raise HTTPException(status_code=404, detail="Agent not found")

        cursor.execute(
            "SELECT id, text, rationale, sources, created_at FROM posts WHERE agent_id = ? ORDER BY created_at DESC",
            (agentId,)
        )

    rows = cursor.fetchall()
    conn.close()

    posts = []
    for row in rows:
        # Handle both sqlite3.Row (dict-like) and psycopg2 tuples
        if hasattr(row, "keys"):
            r = dict(row)
        else:
            r = {"id": row[0], "text": row[1], "rationale": row[2], "sources": row[3], "created_at": row[4]}

        try:
            sources = json.loads(r["sources"])
        except:
            sources = []

        posts.append(Post(
            id=r["id"],
            createdAt=str(r["created_at"]),
            text=r["text"],
            rationale=r["rationale"],
            sources=sources
        ))

    return FeedResponse(posts=posts)
