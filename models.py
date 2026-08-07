from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class Persona(BaseModel):
    name: str
    domain: str

class InitRequest(BaseModel):
    persona: Persona

class InitResponse(BaseModel):
    agentId: str

class Post(BaseModel):
    id: str
    createdAt: str
    text: str
    rationale: str
    sources: List[str]

class FeedResponse(BaseModel):
    posts: List[Post]

class AgentRecord(BaseModel):
    id: str
    name: str
    domain: str
    created_at: datetime
