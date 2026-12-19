"""FastAPI backend for Onboarding Buddy.

Connects the frontend to the Onboarding Buddy agent.
Run from the project root:
    python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
Or just double-click run_web.bat (loads the same LLM config as run.bat).
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# Make sure the project root (parent of backend/) is importable.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _bootstrap_env() -> None:
    """Load the same default LLM settings as run.bat so the web chat has the
    same agent capabilities (Arabic answers + general fallback) without manual
    env setup. Existing environment variables always win. The key is read from
    key.txt (local file, never printed)."""
    # Load API key from key.txt if not already provided.
    if not os.environ.get("OPENAI_API_KEY", "").strip():
        for candidate in [
            ROOT / "key.txt",
            ROOT.parent / "Onboarding_Agent_EN" / "key.txt",
            Path(r"F:\agent2\Onboarding_Agent_EN\key.txt"),
        ]:
            try:
                if candidate.exists():
                    key = candidate.read_text(encoding="utf-8-sig").strip()
                    if key:
                        os.environ["OPENAI_API_KEY"] = key
                        break
            except Exception:
                continue

    # Same defaults as run.bat (only when not already set).
    os.environ.setdefault("OPENAI_BASE_URL", "https://ai-gateway.kilo.ai/api/v1")
    os.environ.setdefault("OPENAI_MODEL", "kilo-auto/free")
    os.environ.setdefault("BUDDY_LLM", "openai")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    # Web-speed defaults: keep original agent quality but avoid extra LLM round-trips.
    # Users can override by setting these env vars before launch.
    os.environ.setdefault("BUDDY_LLM_REPHRASE", "0")
    os.environ.setdefault("BUDDY_LLM_QUERY", "0")


_bootstrap_env()

import config  # noqa: E402
from agent.agent import OnboardingBuddy  # noqa: E402
from tools.data_loader import get_current_user_id, list_users, reset_current_user_id, set_current_user_id  # noqa: E402
from tools.employee_tools import get_my_profile  # noqa: E402

app = FastAPI(
    title="Onboarding Buddy API",
    version="1.0.0",
    description="Backend API that connects the web frontend to the Onboarding Buddy agent.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create the agent once (it builds the document index on startup).
agent: Optional[OnboardingBuddy] = None
agent_error: Optional[str] = None


@app.on_event("startup")
def _startup() -> None:
    global agent, agent_error
    try:
        agent = OnboardingBuddy()
        agent_error = None
    except Exception:
        agent = None
        agent_error = traceback.format_exc()


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    include_trace: bool = False
    user_id: Optional[str] = None


def _result_to_dict(res: Any, include_trace: bool = False) -> Dict[str, Any]:
    return {
        "question": res.question,
        "answer": res.answer,
        "intents": sorted(list(res.intents)),
        "sources": list(res.sources),
        "confidence": round(float(res.confidence), 4),
        "handoffs": list(res.handoffs),
        "flags": list(res.flags),
        "grounded": bool(res.grounded),
        "english_query": res.english_query,
        "query_source": res.query_source,
        "mapping": list(res.mapping),
        "unmapped": list(res.unmapped),
        "general_answer": bool(res.general_answer),
        "answer_language": res.answer_language,
        "trace": [{"kind": k, "text": v} for k, v in res.trace] if include_trace else [],
    }


@app.get("/api/health")
def health() -> Dict[str, Any]:
    profile = None
    profile_error = None
    try:
        profile = get_my_profile()
    except Exception as e:
        profile_error = str(e)
    return {
        "status": "ok" if agent is not None else "degraded",
        "agent_ready": agent is not None,
        "agent_error": agent_error,
        "profile_ready": profile is not None,
        "profile_error": profile_error,
        "llm_provider": config.LLM_PROVIDER or "offline",
        "llm_fallback": bool(config.LLM_FALLBACK),
        "service": "onboarding-buddy-backend",
    }


@app.get("/api/users")
def users() -> Dict[str, Any]:
    try:
        return {"ok": True, "users": list_users(), "current_user_id": get_current_user_id()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not load users: {e}")


@app.get("/api/profile")
def profile(user_id: Optional[str] = None) -> Dict[str, Any]:
    token = None
    try:
        if user_id:
            token = set_current_user_id(user_id)
        return {"ok": True, "profile": get_my_profile(), "user_id": get_current_user_id()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not load profile: {e}")
    finally:
        if token is not None:
            reset_current_user_id(token)


@app.post("/api/ask")
def ask(payload: AskRequest) -> Dict[str, Any]:
    if agent is None:
        raise HTTPException(status_code=503, detail=f"Agent is not ready: {agent_error}")
    question = (payload.question or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question is required.")
    token = None
    try:
        if payload.user_id:
            token = set_current_user_id(payload.user_id)
        res = agent.ask(question)
        return {
            "ok": True,
            "user_id": get_current_user_id(),
            "result": _result_to_dict(res, include_trace=payload.include_trace),
        }
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Agent error: {e}")
    finally:
        if token is not None:
            reset_current_user_id(token)


@app.get("/api/handoffs")
def handoffs(limit: int = 20) -> Dict[str, Any]:
    limit = max(1, min(limit, 200))
    path = Path(config.HANDOFF_LOG)
    items: List[Dict[str, Any]] = []
    if path.exists():
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        for line in lines[-limit:]:
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except Exception:
                items.append({"raw": line})
    return {"ok": True, "count": len(items), "items": list(reversed(items))}


# --- Frontend (static) -----------------------------------------------------
FRONTEND_DIR = ROOT / "frontend"

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def index() -> FileResponse:
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend not found.")
    return FileResponse(str(index_file))


@app.get("/{full_path:path}")
def spa_fallback(full_path: str) -> FileResponse:
    # Serve real static files if they exist; otherwise return the app.
    candidate = (FRONTEND_DIR / full_path).resolve()
    if FRONTEND_DIR.exists() and str(candidate).startswith(str(FRONTEND_DIR.resolve())) and candidate.is_file():
        return FileResponse(str(candidate))
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    raise HTTPException(status_code=404, detail="Not found")
