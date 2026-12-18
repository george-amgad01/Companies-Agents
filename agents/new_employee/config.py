# -*- coding: utf-8 -*-
"""Central settings: paths and limits. All optional settings come from environment variables."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
COMPANY_DATA_PATH = DATA_DIR / "company_data.json"
DOCUMENTS_DIR = DATA_DIR / "documents"
RUNTIME_DIR = Path(os.environ.get("BUDDY_RUNTIME_DIR", ROOT / "runtime"))

MEMORY_PATH = RUNTIME_DIR / "memory.json"
HANDOFF_LOG = RUNTIME_DIR / "handoffs.jsonl"
ACTION_LOG = RUNTIME_DIR / "actions.jsonl"

MIN_CONFIDENCE = 0.30        # lowest retrieval confidence before the agent says "I don't know"
TOP_K = 3                    # number of chunks retrieved
MAX_INPUT_CHARS = 500        # user input length limit
STALE_DOC_DAYS = 180         # warn if a document is older than this
SUMMARIZE_EVERY = 5          # number of recent episodes before they are compressed into a summary

# Optional LLM: BUDDY_LLM=gemini|openai|groq (or any OpenAI-compatible name) with the matching key.
# Without it the agent runs fully offline, exactly as before.
LLM_PROVIDER = os.environ.get("BUDDY_LLM", "").strip().lower()

# The OpenAI-compatible endpoints. BUDDY_LLM=groq uses Groq's OpenAI-compatible API; OPENAI_BASE_URL overrides
# the base URL for any provider (Ollama, LM Studio, OpenRouter, a local test server).
LLM_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "groq": "https://api.groq.com/openai/v1",
}
LLM_BASE_URL = (os.environ.get("OPENAI_BASE_URL", "").strip() or LLM_BASE_URLS.get(LLM_PROVIDER, "")).rstrip("/")

# Which environment variable holds the key for each provider.
LLM_KEY_ENV = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY", "groq": "GROQ_API_KEY"}

# Default model per provider. llama-3.3-70b-versatile was shut down on 16 Aug 2026, so Groq's current general
# chat model is openai/gpt-oss-120b (console.groq.com/docs/models and /docs/deprecations, checked 7 Dec 2026).
# The Gemini default lives in agent/llm.py (gemini-3.8-flash; gemini-1.5-flash is retired).
# Override with OPENAI_MODEL, GROQ_MODEL or GEMINI_MODEL.
LLM_DEFAULT_MODEL = {"openai": "gpt-4o-mini", "groq": "openai/gpt-oss-120b"}

LLM_TIMEOUT = 20             # seconds, one request
# BUDDY_LLM_FALLBACK=0 turns off the general answer for questions the documents do not cover.
LLM_FALLBACK = os.environ.get("BUDDY_LLM_FALLBACK", "1").strip().lower() not in ("0", "false", "no", "off")
# BUDDY_LLM_REPHRASE=0 disables model rewording of grounded answers (faster). Default on to preserve original behavior.
LLM_REPHRASE = os.environ.get("BUDDY_LLM_REPHRASE", "1").strip().lower() not in ("0", "false", "no", "off")
# BUDDY_LLM_QUERY=0 disables model-built English search queries for Arabic questions (faster, glossary-only).
# Default on to preserve original behavior/tests. The web backend sets faster defaults.
LLM_QUERY = os.environ.get("BUDDY_LLM_QUERY", "1").strip().lower() not in ("0", "false", "no", "off")
