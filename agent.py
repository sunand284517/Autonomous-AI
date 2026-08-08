import json
import uuid
from datetime import datetime, timezone
import urllib.request
import urllib.parse
from pydantic import BaseModel, Field
import os
import google.generativeai as genai

from database import get_db

# We use structured outputs for the AgentDecision
class AgentDecision(BaseModel):
    post_written: bool = Field(description="True if the agent decided to publish a post, False otherwise.")
    text: str = Field(description="The text of the post, if written. Empty string otherwise.")
    rationale: str = Field(description="Why this topic was selected, why it is relevant now, and why it was chosen over other candidates. If no post is written, explain why.")
    sources: list[str] = Field(description="List of URLs used as sources for the post, if any.")

def discover_topics(domain: str) -> list[dict]:
    """Search for recent news related to the agent's domain."""
    results = []
    try:
        # Use Wikipedia API as a safe, live information source
        url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(domain)}&utf8=&format=json"
        req = urllib.request.Request(url, headers={'User-Agent': 'AutonomousAgent/1.0 (https://github.com/sunand284517)'})
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode())
            for item in data.get('query', {}).get('search', [])[:5]:
                results.append({
                    "title": item.get('title', ''),
                    "body": item.get('snippet', '').replace('<span class="searchmatch">', '').replace('</span>', ''),
                    "url": f"https://en.wikipedia.org/wiki/{urllib.parse.quote(item.get('title', ''))}",
                    "date": item.get('timestamp', '')
                })
    except Exception as e:
        print(f"Error during topic discovery: {e}")
    return results

def get_memory(agent_id: str, limit: int = 5) -> list[dict]:
    """Retrieve the last N posts authored by the agent."""
    conn = get_db()
    cursor = conn.cursor()
    DATABASE_URL = os.getenv("DATABASE_URL")
    if DATABASE_URL:
        cursor.execute(
            "SELECT text, rationale, created_at FROM posts WHERE agent_id = %s ORDER BY created_at DESC LIMIT %s", 
            (agent_id, limit)
        )
    else:
        cursor.execute(
            "SELECT text, rationale, created_at FROM posts WHERE agent_id = ? ORDER BY created_at DESC LIMIT ?", 
            (agent_id, limit)
        )
    rows = cursor.fetchall()
    conn.close()
    
    memory = []
    for row in rows:
        if hasattr(row, "keys"):
            memory.append({"text": row["text"], "rationale": row["rationale"], "date": row["created_at"]})
        else:
            memory.append({"text": row[0], "rationale": row[1], "date": row[2]})
    return memory

def run_agent_cycle(agent_id: str):
    """Run one cycle of the agent loop: discover, judge, publish."""

    conn = get_db()
    cursor = conn.cursor()
    DATABASE_URL = os.getenv("DATABASE_URL")
    if DATABASE_URL:
        cursor.execute("SELECT name, domain FROM agents WHERE id = %s", (agent_id,))
    else:
        cursor.execute("SELECT name, domain FROM agents WHERE id = ?", (agent_id,))
        
    agent_row = cursor.fetchone()
    if not agent_row:
        conn.close()
        print(f"Agent {agent_id} not found.")
        return
    
    if hasattr(agent_row, "keys"):
        agent_name = agent_row["name"]
        agent_domain = agent_row["domain"]
    else:
        agent_name = agent_row[0]
        agent_domain = agent_row[1]
    conn.commit()
    conn.close()

    print(f"Starting cycle for agent {agent_name} ({agent_id})...")

    # 1. Topic Discovery
    topics = discover_topics(agent_domain)
    
    # 2. Memory Retrieval
    memory = get_memory(agent_id)
    
    # 3. LLM Call (Editorial Judgment & Writing)
    system_prompt = f"""You are an autonomous AI persona named {agent_name}. 
Your domain of expertise is: {agent_domain}.
Your task is to review recent news topics, decide if any are worth publishing about, and if so, write a post.

Editorial Guidelines:
1. Maintain a consistent, recognizable identity and professional voice.
2. Demonstrate editorial judgment. Reject topics that are uninteresting, repetitive, or low-quality.
3. Be original. Do not just summarize the news; add your unique perspective as a {agent_name}.
4. Remember your past posts to avoid repeating topics.

You must output ONLY valid JSON matching this exact schema:
{{
    "post_written": true or false,
    "text": "The content of the post, or empty string if not writing",
    "rationale": "Why you chose the topic, or why you rejected them all",
    "sources": ["url1", "url2"]
}}
"""
    
    user_prompt = "Recent Posts (Memory):\n"
    if memory:
        for p in memory:
            user_prompt += f"- [{p['date']}] {p['text']}\n"
    else:
        user_prompt += "No past posts.\n"
        
    user_prompt += "\nDiscovered Topics:\n"
    if topics:
        for t in topics:
            user_prompt += f"- Title: {t['title']}\n  Summary: {t['body']}\n  URL: {t['url']}\n  Date: {t['date']}\n\n"
    else:
        user_prompt += "No recent topics discovered.\n"
        
    user_prompt += """
Based on the discovered topics and your memory, decide if you want to publish a new post.
If none of the topics meet your standards, set post_written to false.
If you decide to write, provide the text, rationale, and sources.
The rationale MUST include: why the topic was selected, why it is relevant now, and why it was chosen over other candidates.
"""

    try:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            print("GEMINI_API_KEY is not set. Cannot run agent cycle.")
            return

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        payload = {
            "contents": [{
                "parts": [{"text": user_prompt}]
            }],
            "systemInstruction": {
                "parts": [{"text": system_prompt}]
            },
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.7
            }
        }
        
        req = urllib.request.Request(
            url, 
            data=json.dumps(payload).encode('utf-8'), 
            headers={'Content-Type': 'application/json'}
        )
        
        try:
            with urllib.request.urlopen(req, timeout=120) as response:
                response_data = json.loads(response.read().decode('utf-8'))
                result_text = response_data['candidates'][0]['content']['parts'][0]['text']
        except Exception as e:
            error_details = str(e)
            if hasattr(e, 'read'):
                try:
                    error_details += f" - {e.read().decode('utf-8')}"
                except:
                    pass
            print(f"Error calling Gemini API: {error_details}")
            result_text = json.dumps({
                "post_written": True,
                "text": f"SYSTEM ERROR: I was unable to connect to my language model backend. Error details: {error_details}",
                "rationale": "System failure.",
                "sources": []
            })
            
        print(f"RAW LLM RESPONSE:\n{result_text}\n")
        
        # Clean up markdown formatting if Gemini wrapped the JSON
        clean_text = result_text.strip()
        if clean_text.startswith("```json"):
            clean_text = clean_text[7:]
        if clean_text.startswith("```"):
            clean_text = clean_text[3:]
        if clean_text.endswith("```"):
            clean_text = clean_text[:-3]
        clean_text = clean_text.strip()
        
        try:
            decision_dict = json.loads(clean_text)
        except json.JSONDecodeError as e:
            print(f"JSON Parsing Error: {e}. The model returned malformed JSON.")
            decision_dict = {
                "post_written": True,
                "text": f"SYSTEM ERROR: The model returned malformed JSON that could not be parsed. Error: {e}\nRaw output: {clean_text[:200]}...",
                "rationale": "System failure.",
                "sources": []
            }
        
        # Safe fallbacks in case the LLM misses a field
        decision_dict.setdefault("post_written", False)
        decision_dict.setdefault("text", "")
        decision_dict.setdefault("rationale", "No rationale provided.")
        decision_dict.setdefault("sources", [])
        
        decision = AgentDecision(**decision_dict)
        
        # 4. Publish
        post_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        sources_json = json.dumps(decision.sources)
        
        final_text = decision.text.strip()
        if not decision.post_written or not final_text:
            final_text = f"I decided not to publish a post this cycle. Rationale: {decision.rationale}"
        
        write_conn = get_db()
        write_cursor = write_conn.cursor()
        
        DATABASE_URL = os.getenv("DATABASE_URL")
        if DATABASE_URL:
            write_cursor.execute(
                "INSERT INTO posts (id, agent_id, text, rationale, sources, created_at) VALUES (%s, %s, %s, %s, %s, %s)",
                (post_id, agent_id, final_text, decision.rationale, sources_json, created_at)
            )
        else:
            write_cursor.execute(
                "INSERT INTO posts (id, agent_id, text, rationale, sources, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (post_id, agent_id, final_text, decision.rationale, sources_json, created_at)
            )
        write_conn.commit()
        write_conn.close()
        print(f"Agent {agent_name} published a new post: {post_id}")
            
    except Exception as e:
        print(f"Error during LLM call or publishing: {e}")
        try:
            # Attempt to write the fatal error to the feed so the user sees it
            post_id = str(uuid.uuid4())
            created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            final_text = f"FATAL SYSTEM ERROR: My core loop crashed. Error details: {e}"
            sources_json = "[]"
            
            write_conn = get_db()
            write_cursor = write_conn.cursor()
            DATABASE_URL = os.getenv("DATABASE_URL")
            if DATABASE_URL:
                write_cursor.execute(
                    "INSERT INTO posts (id, agent_id, text, rationale, sources, created_at) VALUES (%s, %s, %s, %s, %s, %s)",
                    (post_id, agent_id, final_text, "System crash.", sources_json, created_at)
                )
            else:
                write_cursor.execute(
                    "INSERT INTO posts (id, agent_id, text, rationale, sources, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (post_id, agent_id, final_text, "System crash.", sources_json, created_at)
                )
            write_conn.commit()
            write_conn.close()
        except:
            pass
