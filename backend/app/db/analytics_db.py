import sqlite3
from pathlib import Path
from typing import Any

# ── Database path ─────────────────────────────────────────────────────────────
# Use the analytics.db that already exists in the project root.
_DB_DIR = Path(__file__).resolve().parents[3]   # project root (market_intelligence_agent/)
ANALYTICS_DB_PATH = str(_DB_DIR / "analytics.db")


def get_db_connection():
    """Returns a connected sqlite3 connection with row_factory=sqlite3.Row."""
    conn = sqlite3.connect(ANALYTICS_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")   # Better concurrency
    return conn


def init_db() -> None:
    """Initializes the SQLite database with required tables if they don't exist."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Workflows
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS workflows (
        workflow_id TEXT PRIMARY KEY,
        topic TEXT,
        status TEXT,
        execution_time_s REAL,
        planner_time_s REAL,
        research_time_s REAL,
        analysis_time_s REAL,
        writer_time_s REAL,
        reflection_time_s REAL,
        verification_time_s REAL,
        approval_time_s REAL,
        rag_time_s REAL,
        llm_provider TEXT,
        llm_model TEXT,
        token_usage INTEGER,
        estimated_cost REAL,
        reflection_score INTEGER,
        verification_score INTEGER,
        confidence_score INTEGER,
        approval_status TEXT,
        revision_count INTEGER,
        failure_count INTEGER,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 2. Agent Metrics
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS agent_metrics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workflow_id TEXT,
        agent_type TEXT,
        execution_count INTEGER,
        success_count INTEGER,
        failure_count INTEGER,
        total_duration_s REAL,
        token_usage INTEGER,
        FOREIGN KEY(workflow_id) REFERENCES workflows(workflow_id) ON DELETE CASCADE
    )
    ''')

    # 3. LLM Metrics
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS llm_metrics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workflow_id TEXT,
        provider TEXT,
        model TEXT,
        calls_count INTEGER,
        fallback_count INTEGER,
        retry_count INTEGER,
        total_latency_s REAL,
        token_usage INTEGER,
        success_count INTEGER,
        failure_count INTEGER,
        FOREIGN KEY(workflow_id) REFERENCES workflows(workflow_id) ON DELETE CASCADE
    )
    ''')

    # 4. RAG Metrics
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS rag_metrics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workflow_id TEXT,
        docs_uploaded INTEGER,
        chunks_generated INTEGER,
        avg_similarity REAL,
        memory_hits INTEGER,
        memory_misses INTEGER,
        retrieval_time_s REAL,
        FOREIGN KEY(workflow_id) REFERENCES workflows(workflow_id) ON DELETE CASCADE
    )
    ''')

    # 5. Human Reviews
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS human_reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workflow_id TEXT,
        approval_status TEXT,
        revision_requested INTEGER,
        duration_s REAL,
        FOREIGN KEY(workflow_id) REFERENCES workflows(workflow_id) ON DELETE CASCADE
    )
    ''')

    # 6. Recommendations
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS recommendations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workflow_id TEXT,
        recommendation_text TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(workflow_id) REFERENCES workflows(workflow_id) ON DELETE CASCADE
    )
    ''')

    conn.commit()
    conn.close()


# SQLite is always available — safe to init at import time.
try:
    init_db()
except Exception as e:
    import logging
    logging.getLogger(__name__).warning(f"Could not initialize SQLite analytics tables: {e}")
