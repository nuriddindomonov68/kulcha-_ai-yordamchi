import sqlite3
from contextlib import contextmanager
from pathlib import Path
from app.config import settings

@contextmanager
def connect():
    path = Path(settings.DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def _columns(conn, table):
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}

def init_db():
    with connect() as conn:
        conn.executescript('''
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL,
            role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_conv_user ON conversations(user_id, id);
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL,
            content TEXT NOT NULL, category TEXT NOT NULL DEFAULT 'general',
            importance INTEGER NOT NULL DEFAULT 3, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(user_id, content)
        );
        CREATE INDEX IF NOT EXISTS idx_mem_user ON memories(user_id);
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL,
            title TEXT NOT NULL, due_at TEXT, is_done INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            title TEXT NOT NULL,
            is_done INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_plans_user ON plans(user_id, is_done);
        CREATE TABLE IF NOT EXISTS plan_steps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
            step_order INTEGER NOT NULL,
            title TEXT NOT NULL,
            is_done INTEGER NOT NULL DEFAULT 0,
            completed_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_plan_steps_plan ON plan_steps(plan_id, step_order);
        CREATE TABLE IF NOT EXISTS user_personality (
            user_id TEXT PRIMARY KEY,
            persona_name TEXT NOT NULL DEFAULT 'Companion',
            tone TEXT NOT NULL DEFAULT 'friendly',
            verbosity TEXT NOT NULL DEFAULT 'balanced',
            humor TEXT NOT NULL DEFAULT 'light',
            initiative TEXT NOT NULL DEFAULT 'balanced',
            custom_instructions TEXT NOT NULL DEFAULT '',
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        ''')
        existing = _columns(conn, "memories")
        migrations = {
            "memory_type": "TEXT NOT NULL DEFAULT 'profile'",
            "tags_json": "TEXT NOT NULL DEFAULT '[]'",
            "confidence": "REAL NOT NULL DEFAULT 0.9",
            "source": "TEXT NOT NULL DEFAULT 'conversation'",
            "last_accessed": "TEXT",
            "archived": "INTEGER NOT NULL DEFAULT 0",
        }
        for name, sql_type in migrations.items():
            if name not in existing:
                conn.execute(f"ALTER TABLE memories ADD COLUMN {name} {sql_type}")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_mem_user_type ON memories(user_id, memory_type, archived)")
        conn.execute("UPDATE memories SET memory_type=CASE WHEN category='preference' THEN 'preference' WHEN category IN ('study','work','goal') THEN 'profile' ELSE 'semantic' END WHERE memory_type IS NULL OR memory_type=''")

def save_message(user_id, role, content):
    with connect() as conn:
        conn.execute("INSERT INTO conversations(user_id, role, content) VALUES (?, ?, ?)", (user_id, role, content))

def recent_messages(user_id, limit=12):
    with connect() as conn:
        rows = conn.execute("SELECT role, content FROM conversations WHERE user_id=? ORDER BY id DESC LIMIT ?", (user_id, limit)).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]
