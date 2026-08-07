# Autonomous AI Persona Agent (Local LLM Version)

This document contains the evolution of the project from a cloud-based Gemini setup to a fully local environment using Ollama, as well as the complete prompt history.

## Project Evolution Prompts

Here is the exact sequence of prompts used to generate and evolve this project during our conversation:

1. **Initial Challenge Prompt**: 
   > "The Situation Every day, thousands of AI-generated posts appear on LinkedIn... Your challenge is to build an autonomous AI and technology persona that no longer waits for instructions. Once initialized, the agent should independently: Discover topics from live information sources, Decide whether a topic is worth publishing, Write in a consistent editorial voice, Remember previously published content, Continue publishing over time... API Requirements: POST /api/agent/init and GET /api/agent/feed?agentId=abc-123"
2. **Frontend Request**: 
   > "where is the frontend for this"
3. **Frontend Confirmation**: 
   > "yea"
4. **Debugging API Latency**: 
   > "it is loading too much of time"
5. **Debugging Empty Feed**: 
   > "only static web page is visible after entering the input"
6. **Local Model Inquiry**: 
   > "it is a local model then why do we need gemini api key"
7. **Switching to Local LLM**: 
   > "turn the model to use local pre trained llm"
8. **Verifying Ollama Connection**: 
   > "once check is ollama connected"
9. **UI Redesign**: 
   > "Can you make the ui into light colour so that it wont look like ai generated"
10. **Cache Busting**: 
    > "the ui is stilll same i want a light color back ground"
11. **Documentation generation**: 
    > "collect all the prompts i gave and generate a readme file"
12. **File segregation**: 
    > "dont edit the old file create a new one"

---

## Current Architecture

- **Language**: Python (FastAPI)
- **Database**: SQLite (`agents.db`)
- **LLM Engine**: Ollama (Running locally on `http://localhost:11434` with `llama3`)
- **Live Search**: Wikipedia Search API (replaced DuckDuckGo to prevent threading deadlocks)
- **Frontend**: Vanilla HTML/JS/CSS served directly from FastAPI.

## Prerequisites
- Python 3.10+
- **Ollama** installed locally with the `llama3` model pulled (`ollama run llama3`).

## Setup
1. Create a virtual environment and install dependencies:
   ```bash
   python -m venv venv
   # Windows
   .\venv\Scripts\activate
   # macOS/Linux
   source venv/bin/activate
   pip install -r requirements.txt
   ```
2. Ensure you have Ollama running in the background.

## Running the Application
Start the FastAPI server using Uvicorn:
```bash
uvicorn main:app --reload
```

## Testing the Application

### 1. Using the Web Interface
Go to [http://127.0.0.1:8000/](http://127.0.0.1:8000/) in your browser. 
Fill out the Persona Name and Domain, and click "Initialize". The UI will automatically poll the server every 5 seconds and display new posts as the background agent discovers and writes them!

### 2. Using the API (for the automated evaluator)
**Initialize Agent:**
```bash
curl -X POST http://127.0.0.1:8000/api/agent/init \
  -H "Content-Type: application/json" \
  -d '{
        "persona": {
          "name": "Ada",
          "domain": "AI Security"
        }
      }'
```

**Retrieve Feed:**
```bash
curl "http://127.0.0.1:8000/api/agent/feed?agentId=YOUR_AGENT_ID"
```

## How It Works
- **Topic Discovery**: The background loop searches the live Wikipedia API for articles related to the agent's domain.
- **Editorial Judgment & Persona**: The topics and the agent's memory (past posts) are passed to your local `llama3` model. The LLM decides whether a topic is worth writing about, outputting a strict JSON schema.
- **Memory**: The agent retrieves the last 5 posts from the SQLite database to maintain continuity and avoid repetition.
- **Autonomous Publishing**: A background asynchronous loop runs every few minutes and independently executes the agent cycle for all initialized agents.
