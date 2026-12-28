"""The production API: login, rate limit, plan, approve, chat list."""
import logging
import time
import uuid
from collections import defaultdict, deque
from fastapi import Depends, FastAPI, HTTPException
from langgraph.types import Command
from pydantic import BaseModel, Field
from . import memory
from .auth import current_user
from .features import install
from .guardrails import check_input
from .observability import run_config
from .settings import env

install()
from graph import app as travel_graph  # your existing graph, unchanged

log = logging.getLogger("prod")
hits = defaultdict(deque)


app = FastAPI(title="AI Travel Planner")


def limited_user(user: str = Depends(current_user)):
    now, recent = time.monotonic(), hits[user]
    while recent and now - recent[0] > 60:
        recent.popleft()
    if len(recent) >= int(env("RATE_PER_MINUTE", "10")):
        raise HTTPException(429, "Too many requests")
    recent.append(now)
    return user


class Plan(BaseModel):
    query: str = Field(min_length=3, max_length=2000)


class Approval(BaseModel):
    thread_id: str
    approved: bool
    feedback: str = Field("", max_length=1000)


def run(value, user, thread):
    config = run_config(user, thread)
    try:
        try:
            out = travel_graph.invoke(value, config)
        except Exception:
            log.exception("workflow failed, retrying from the last saved step")
            out = travel_graph.invoke(None, config)
    except Exception:
        log.exception("workflow failed")
        raise HTTPException(500, "Planning failed. Try again.")
    waiting = "__interrupt__" in out
    plan = out.get("itinerary", "") if waiting else out.get("final_response", "")
    return {"thread_id": thread, "plan": plan, "needs_approval": waiting}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/plan")
def plan(body: Plan, user: str = Depends(limited_user)):
    if problem := check_input(body.query):
        raise HTTPException(400, problem)
    thread = str(uuid.uuid4())
    memory.save_chat(user, thread, body.query)
    state = {"user_query": body.query, "messages": [], "llm_calls": 0, "user_id": user}
    return run(state, user, thread)


@app.post("/approve")
def approve(body: Approval, user: str = Depends(limited_user)):
    if not memory.owns(user, body.thread_id):
        raise HTTPException(404, "Chat not found")
    if not body.approved and (problem := check_input(body.feedback) or (None if body.feedback.strip() else "Feedback is required")):
        raise HTTPException(400, problem)
    state = travel_graph.get_state(run_config(user, body.thread_id))
    if not state.next:
        raise HTTPException(409, "Nothing is waiting for approval")
    return run(Command(resume=body.model_dump()), user, body.thread_id)


@app.get("/chats")
def chat_list(user: str = Depends(current_user)):
    return memory.chats(user)
