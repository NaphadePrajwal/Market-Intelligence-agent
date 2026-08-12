import sqlite3
from pathlib import Path

# ── Database path ─────────────────────────────────────────────────────────────
_DB_DIR = Path(__file__).resolve().parents[3]   # project root
ANALYTICS_DB_PATH = str(_DB_DIR / "analytics.db")


def get_export_db_connection():
    """Returns a connected sqlite3 connection with row_factory=sqlite3.Row."""
    conn = sqlite3.connect(ANALYTICS_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_export_db() -> None:
    """Initializes the SQLite database with required export tables if they don't exist."""
    conn = get_export_db_connection()
    cursor = conn.cursor()

    # 1. Export History
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS export_history (
        id TEXT PRIMARY KEY,
        workflow_id TEXT NOT NULL,
        format TEXT NOT NULL,
        status TEXT DEFAULT 'pending',
        file_path TEXT,
        file_size INTEGER DEFAULT 0,
        download_count INTEGER DEFAULT 0,
        error_details TEXT,
        generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        completed_at TIMESTAMP
    )
    ''')

    # 2. Export Customization
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS export_customization (
        id TEXT PRIMARY KEY,
        theme_name TEXT NOT NULL,
        company_name TEXT,
        logo_url TEXT,
        brand_colors_json TEXT,
        font_family TEXT,
        header_text TEXT,
        footer_text TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    conn.commit()
    conn.close()


# SQLite is always available — safe to init at import time.
try:
    init_export_db()
except Exception as e:
    import logging
    logging.getLogger(__name__).warning(f"Could not initialize SQLite export tables: {e}")

