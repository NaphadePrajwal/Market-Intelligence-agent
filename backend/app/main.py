"""
main.py
FastAPI application layer — exposes the multi-agent research engine via HTTP.

Endpoints:
  GET  /api/health    -> liveness probe
  POST /api/research  -> run the agent crew, return the markdown report
  GET  /api/reports   -> list all reports saved to disk
  GET  /api/reports/{filename} -> fetch a specific saved report
"""

import os
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Always resolve .env relative to this file so it loads correctly
# regardless of the directory uvicorn is launched from.
_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=_ENV_FILE, override=True)

# Import the crew runner (done after load_dotenv so env vars are available)
from app.agents.research_crew import run_market_research

# ── Thread pool for running blocking crew work off the async event loop ────────
# Using a single-worker pool so only one research job runs at a time (Groq
# rate-limits are per-key; parallel jobs would hit 429 errors).
_executor = ThreadPoolExecutor(max_workers=1)

# ── App setup ─────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Market Intelligence Agent API",
    description=(
        "Autonomous multi-agent market research system powered by LangChain + Groq. "
        "Submit any topic and receive a full executive intelligence report."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"
REPORTS_DIR.mkdir(exist_ok=True)

# Placeholder value written by the template — treat as unconfigured
_PLACEHOLDER_KEY = "your_groq_api_key_here"


def _is_key_configured() -> bool:
    key = os.getenv("GROQ_API_KEY", "")
    return bool(key) and key != _PLACEHOLDER_KEY


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class ResearchRequest(BaseModel):
    topic: str = Field(
        ...,
        min_length=3,
        max_length=500,
        description="The market, industry trend, or research topic to analyse.",
        examples=["Global EV Battery Market 2025"],
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/api/health", tags=["System"])
async def health_check():
    """Liveness probe — confirms the backend is up and API key is configured."""
    key_ok = _is_key_configured()
    return {
        "status": "ok" if key_ok else "degraded",
        "timestamp": datetime.now().isoformat(),
        "groq_key_configured": key_ok,
        "model": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
    }


@app.post("/api/research", tags=["Research"])
async def run_research(request: ResearchRequest):
    """
    Deploy the two-agent research crew for the given topic.

    The blocking crew work runs inside a ThreadPoolExecutor so the FastAPI
    event loop is never blocked. Typical duration: 60-180 seconds.

    Returns:
        {
            "report":       "<full markdown report string>",
            "topic":        "<original topic string>",
            "generated_at": "<ISO-8601 timestamp>",
            "saved_path":   "<absolute path to .md file on disk>"
        }
    """
    if not _is_key_configured():
        raise HTTPException(
            status_code=503,
            detail=(
                "GROQ_API_KEY is not configured or is still set to the placeholder value. "
                "Edit backend/.env, replace 'your_groq_api_key_here' with your real key, "
                "and restart the server. Get a free key at https://console.groq.com"
            ),
        )

    try:
        # Run the synchronous crew pipeline in a thread so the async event
        # loop stays free to handle health checks and other requests.
        loop = asyncio.get_event_loop()
        report_text, saved_path = await loop.run_in_executor(
            _executor,
            lambda: run_market_research(topic=request.topic),
        )

        return {
            "report":       report_text,
            "topic":        request.topic,
            "generated_at": datetime.now().isoformat(),
            "saved_path":   str(saved_path),
        }

    except EnvironmentError as e:
        raise HTTPException(status_code=503, detail=str(e))

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Research crew encountered an error: {str(e)}",
        )


@app.get("/api/reports", tags=["Reports"])
async def list_reports():
    """Return metadata for all previously saved markdown reports."""
    files = sorted(REPORTS_DIR.glob("*.md"), reverse=True)
    reports = []
    for f in files:
        if f.name == "README.md":
            continue
        stat = f.stat()
        reports.append({
            "filename":     f.name,
            "topic_slug":   "_".join(f.stem.split("_")[2:]),
            "created_at":   datetime.fromtimestamp(stat.st_ctime).isoformat(),
            "size_bytes":   stat.st_size,
        })
    return {"reports": reports, "count": len(reports)}


@app.get("/api/reports/{filename}", tags=["Reports"])
async def get_report(filename: str):
    """Fetch the markdown content of a previously saved report by filename."""
    filepath = REPORTS_DIR / filename
    if not filepath.exists() or filepath.suffix != ".md":
        raise HTTPException(status_code=404, detail=f"Report '{filename}' not found.")
    return {"filename": filename, "report": filepath.read_text(encoding="utf-8")}
