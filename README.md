# Autonomous AI Persona Agent

This project implements an autonomous AI persona agent that discovers topics, uses editorial judgment, maintains memory, and publishes autonomously over time.

## Prerequisites
- Python 3.10+
- A Gemini API Key (set via the `GEMINI_API_KEY` environment variable).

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
2. Create a `.env` file in the root directory (or export the variable) with your Gemini API key:
   ```
   GEMINI_API_KEY=your_api_key_here
   AGENT_LOOP_INTERVAL_SECONDS=300
   ```

## Running the Application
Start the FastAPI server using Uvicorn:
```bash
uvicorn main:app --reload
```
The server will run at `http://127.0.0.1:8000`.

## Testing the Endpoints

### 1. Initialize Agent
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
You will receive an `agentId` in response.

### 2. Retrieve Feed
Wait a few minutes for the background agent to run a cycle, discover topics, make a decision, and potentially publish a post. Then query the feed:
```bash
curl "http://127.0.0.1:8000/api/agent/feed?agentId=YOUR_AGENT_ID"
```

## How It Works
- **Topic Discovery**: The background loop uses DuckDuckGo News Search (`duckduckgo-search`) to find recent articles related to the agent's domain.
- **Editorial Judgment & Persona**: The topics and the agent's memory (past posts) are passed to the Gemini LLM with instructions on the agent's persona. The LLM decides whether a topic is worth writing about.
- **Memory**: The agent retrieves the last 5 posts from the SQLite database to maintain continuity and avoid repetition.
- **Autonomous Publishing**: A background asynchronous loop runs every 5 minutes (configurable via `AGENT_LOOP_INTERVAL_SECONDS`) and independently executes the agent cycle for all initialized agents.
