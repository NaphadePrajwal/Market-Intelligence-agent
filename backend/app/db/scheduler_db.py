import sqlite3
from pathlib import Path

# ── Database path ─────────────────────────────────────────────────────────────
_DB_DIR = Path(__file__).resolve().parents[3]   # project root
ANALYTICS_DB_PATH = str(_DB_DIR / "analytics.db")


def get_scheduler_db_connection():
    """Returns a connected sqlite3 connection with row_factory=sqlite3.Row."""
    conn = sqlite3.connect(ANALYTICS_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_scheduler_db() -> None:
    """Initializes the SQLite database with required scheduler tables if they don't exist."""
    conn = get_scheduler_db_connection()
    cursor = conn.cursor()

    # 1. Workflow Templates
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS workflow_templates (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        description TEXT,
        query TEXT NOT NULL,
        configuration TEXT,
        tags TEXT,
        is_archived INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 2. Schedules
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS schedules (
        id TEXT PRIMARY KEY,
        template_id TEXT NOT NULL,
        trigger_type TEXT NOT NULL,
        cron_expr TEXT,
        interval_seconds INTEGER,
        run_date TIMESTAMP,
        timezone TEXT DEFAULT 'UTC',
        next_run_time TIMESTAMP,
        status TEXT DEFAULT 'active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(template_id) REFERENCES workflow_templates(id) ON DELETE CASCADE
    )
    ''')

    # 3. Execution History
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS execution_history (
        id TEXT PRIMARY KEY,
        schedule_id TEXT,
        template_id TEXT,
        workflow_id TEXT,
        execution_source TEXT,
        start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        end_time TIMESTAMP,
        status TEXT,
        duration_s REAL,
        metrics TEXT,
        error_details TEXT,
        FOREIGN KEY(template_id) REFERENCES workflow_templates(id) ON DELETE SET NULL,
        FOREIGN KEY(schedule_id) REFERENCES schedules(id) ON DELETE SET NULL
    )
    ''')

    # 4. Notification Settings
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS notification_settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        template_id TEXT NOT NULL,
        email_enabled INTEGER DEFAULT 0,
        slack_enabled INTEGER DEFAULT 0,
        webhook_enabled INTEGER DEFAULT 0,
        webhook_url TEXT,
        FOREIGN KEY(template_id) REFERENCES workflow_templates(id) ON DELETE CASCADE
    )
    ''')

    conn.commit()
    conn.close()


# SQLite is always available — safe to init at import time.
try:
    init_scheduler_db()
except Exception as e:
    import logging
    logging.getLogger(__name__).warning(f"Could not initialize SQLite scheduler tables: {e}")



