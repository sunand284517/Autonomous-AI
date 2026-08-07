import asyncio
import os
import uuid
from datetime import datetime, timezone
import json
from fastapi import FastAPI, HTTPException, BackgroundTasks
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

# Interval in seconds for the agent loop
LOOP_INTERVAL = int(os.getenv("AGENT_LOOP_INTERVAL_SECONDS", 300))

async def background_agent_loop():
    while True:
        try:
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM agents")
            agents = cursor.fetchall()
            conn.close()

            for agent_row in agents:
                agent_id = agent_row["id"]
                # Run the synchronous agent cycle in a separate thread
                await asyncio.to_thread(run_agent_cycle, agent_id)
        except Exception as e:
            print(f"Error in background loop: {e}")
        
        await asyncio.sleep(LOOP_INTERVAL)

@app.on_event("startup")
async def startup_event():
    init_db()
    # Start the continuous background loop
    asyncio.create_task(background_agent_loop())
    print(f"Started background agent loop (interval: {LOOP_INTERVAL}s)")

@app.post("/api/agent/init", response_model=InitResponse)
async def init_agent(req: InitRequest):
    agent_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO agents (id, name, domain, created_at) VALUES (?, ?, ?, ?)",
        (agent_id, req.persona.name, req.persona.domain, created_at)
    )
    conn.commit()
    conn.close()
    
    # Optionally trigger an immediate run for this agent so the first post happens soon
    asyncio.create_task(asyncio.to_thread(run_agent_cycle, agent_id))
    
    return InitResponse(agentId=agent_id)

@app.get("/api/agent/feed", response_model=FeedResponse)
async def get_feed(agentId: str):
    conn = get_db()
    cursor = conn.cursor()
    
    # Check if agent exists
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
        try:
            sources = json.loads(row["sources"])
        except:
            sources = []
            
        posts.append(Post(
            id=row["id"],
            createdAt=row["created_at"],
            text=row["text"],
            rationale=row["rationale"],
            sources=sources
        ))
        
    return FeedResponse(posts=posts)
