import sqlite3
import os

DB_PATH = os.path.join("data", "luna.db")

def init_db():
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            title TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS day_summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL UNIQUE,
            day_label TEXT NOT NULL,
            date TEXT NOT NULL,
            summary TEXT,
            compression_level INTEGER DEFAULT 0,
            last_compressed_at DATETIME,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS memory_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            date TEXT NOT NULL,          -- ISO format "YYYY-MM-DD"
            time TEXT,                   -- "HH:MM" 24hr format, NULL if no specific time
            completed INTEGER DEFAULT 0, -- 0 = pending, 1 = done
            reminded INTEGER DEFAULT 0,  -- 0 = not yet reminded, 1 = reminder sent
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def save_message(session_id, role, content):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
              (session_id, role, content))
    conn.commit()
    conn.close()

def load_messages(session_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT role, content FROM messages WHERE session_id=? ORDER BY id", (session_id,))
    rows = c.fetchall()
    conn.close()
    return [{"role": r, "content": c} for r, c in rows]

def get_all_sessions():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, title FROM sessions ORDER BY created_at DESC")
    rows = c.fetchall()
    conn.close()
    return rows

def get_all_sessions_with_summaries() -> list:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT s.id, s.title, date(s.created_at),
               ds.summary, ds.compression_level
        FROM sessions s
        LEFT JOIN day_summaries ds ON s.id = ds.session_id
        ORDER BY s.created_at DESC
    """)
    rows = c.fetchall()
    conn.close()
    return [
        {
            "session_id": r[0],
            "title": r[1],
            "date": r[2],
            "summary": r[3],
            "compression_level": r[4]
        }
        for r in rows
    ]


def create_session(session_id, title="New Chat"):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO sessions (id, title) VALUES (?, ?)", (session_id, title))
    conn.commit()
    conn.close()

def update_session_title(session_id, title):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE sessions SET title=? WHERE id=?", (title, session_id))
    conn.commit()
    conn.close()


def get_session_date(session_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT date(created_at) FROM sessions WHERE id=?", (session_id,))
    row = c.fetchone()
    conn.close()
    if row and row[0]:
        return row[0]
    return None


def get_session_title(session_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT title FROM sessions WHERE id=?", (session_id,))
    row = c.fetchone()
    conn.close()
    return row[0] if row and row[0] else None


def save_day_summary(session_id, day_label, date, summary):
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(
            """
            INSERT INTO day_summaries (session_id, day_label, date, summary)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                day_label=excluded.day_label,
                date=excluded.date,
                summary=excluded.summary
            """,
            (session_id, day_label, date, summary)
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"save_day_summary error: {e}")


def get_day_summary(session_id):
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(
            "SELECT session_id, day_label, date, summary, compression_level FROM day_summaries WHERE session_id=?",
            (session_id,)
        )
        row = c.fetchone()
        conn.close()
        if not row:
            return None
        return {
            "session_id": row[0],
            "day_label": row[1],
            "date": row[2],
            "summary": row[3],
            "compression_level": row[4]
        }
    except Exception as e:
        print(f"get_day_summary error: {e}")
        return None


def get_all_summaries():
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(
            "SELECT session_id, day_label, date, summary, compression_level FROM day_summaries ORDER BY date DESC"
        )
        rows = c.fetchall()
        conn.close()
        return [
            {
                "session_id": r[0],
                "day_label": r[1],
                "date": r[2],
                "summary": r[3],
                "compression_level": r[4]
            }
            for r in rows
        ]
    except Exception as e:
        print(f"get_all_summaries error: {e}")
        return []


def update_summary_text(session_id, new_text):
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("UPDATE day_summaries SET summary=? WHERE session_id=?", (new_text, session_id))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"update_summary_text error: {e}")


def update_compression_level(session_id, level):
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(
            "UPDATE day_summaries SET compression_level=?, last_compressed_at=CURRENT_TIMESTAMP WHERE session_id=?",
            (level, session_id)
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"update_compression_level error: {e}")


def get_setting(key, default=None):
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT value FROM memory_settings WHERE key=?", (key,))
        row = c.fetchone()
        conn.close()
        if row is None:
            return default
        return row[0]
    except Exception as e:
        print(f"get_setting error: {e}")
        return default


def set_setting(key, value):
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO memory_settings (key, value) VALUES (?, ?)", (key, value))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"set_setting error: {e}")


def search_summaries(query):
    try:
        pattern = f"%{query}%"
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(
            "SELECT session_id, day_label, date, summary, compression_level FROM day_summaries "
            "WHERE day_label LIKE ? OR summary LIKE ? "
            "ORDER BY date DESC",
            (pattern, pattern)
        )
        rows = c.fetchall()
        conn.close()
        return [
            {
                "session_id": r[0],
                "day_label": r[1],
                "date": r[2],
                "summary": r[3],
                "compression_level": r[4]
            }
            for r in rows
        ]
    except Exception as e:
        print(f"search_summaries error: {e}")
        return []


def get_summaries_older_than_days(days, max_compression_level):
    try:
        interval = f"-{int(days)} days"
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(
            "SELECT session_id, day_label, date, summary, compression_level FROM day_summaries "
            "WHERE date(date) <= date('now', ?) AND compression_level <= ? "
            "ORDER BY date DESC",
            (interval, int(max_compression_level))
        )
        rows = c.fetchall()
        conn.close()
        return [
            {
                "session_id": r[0],
                "day_label": r[1],
                "date": r[2],
                "summary": r[3],
                "compression_level": r[4]
            }
            for r in rows
        ]
    except Exception as e:
        print(f"get_summaries_older_than_days error: {e}")
        return []


# ====== TASKS FUNCTIONS ======

def add_task(title, date, time=None, description=None) -> int:
    """INSERT into tasks, return the new row id"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    try:
        c.execute(
            "INSERT INTO tasks (title, date, time, description) VALUES (?, ?, ?, ?)",
            (title, date, time, description)
        )
        conn.commit()
        return c.lastrowid
    except Exception as e:
        print(f"add_task error: {e}")
        return -1
    finally:
        conn.close()


def get_tasks_for_date(date_str) -> list:
    """SELECT all tasks WHERE date=date_str ORDER BY time ASC NULLS LAST"""
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(
            "SELECT id, title, description, date, time, completed, reminded FROM tasks "
            "WHERE date=? ORDER BY time ASC, id ASC",
            (date_str,)
        )
        rows = c.fetchall()
        conn.close()
        return [
            {
                "id": r[0],
                "title": r[1],
                "description": r[2],
                "date": r[3],
                "time": r[4],
                "completed": r[5],
                "reminded": r[6]
            }
            for r in rows
        ]
    except Exception as e:
        print(f"get_tasks_for_date error: {e}")
        return []


def get_upcoming_tasks(days_ahead=7) -> list:
    """SELECT tasks WHERE date BETWEEN today and today+days_ahead AND completed=0, ORDER BY date ASC, time ASC"""
    try:
        import datetime
        today = datetime.date.today().isoformat()
        future = (datetime.date.today() + datetime.timedelta(days=days_ahead)).isoformat()
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(
            "SELECT id, title, description, date, time, completed, reminded FROM tasks "
            "WHERE date BETWEEN ? AND ? AND completed=0 "
            "ORDER BY date ASC, time ASC",
            (today, future)
        )
        rows = c.fetchall()
        conn.close()
        return [
            {
                "id": r[0],
                "title": r[1],
                "description": r[2],
                "date": r[3],
                "time": r[4],
                "completed": r[5],
                "reminded": r[6]
            }
            for r in rows
        ]
    except Exception as e:
        print(f"get_upcoming_tasks error: {e}")
        return []


def complete_task(task_id):
    """UPDATE tasks SET completed=1 WHERE id=?"""
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("UPDATE tasks SET completed=1 WHERE id=?", (task_id,))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"complete_task error: {e}")


def delete_task(task_id):
    """DELETE FROM tasks WHERE id=?"""
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"delete_task error: {e}")


def update_task(task_id, title=None, date=None, time=None, description=None):
    """UPDATE only the fields that are not None"""
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        updates = []
        params = []
        if title is not None:
            updates.append("title=?")
            params.append(title)
        if date is not None:
            updates.append("date=?")
            params.append(date)
        if time is not None:
            updates.append("time=?")
            params.append(time)
        if description is not None:
            updates.append("description=?")
            params.append(description)
        if updates:
            params.append(task_id)
            query = "UPDATE tasks SET " + ", ".join(updates) + " WHERE id=?"
            c.execute(query, params)
            conn.commit()
        conn.close()
    except Exception as e:
        print(f"update_task error: {e}")


def get_pending_reminders() -> list:
    """SELECT tasks WHERE completed=0 AND reminded=0 AND date=today AND time IS NOT NULL AND time <= current time"""
    try:
        import datetime
        today = datetime.date.today().isoformat()
        now = datetime.datetime.now().time()
        now_str = now.strftime("%H:%M")
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(
            "SELECT id, title, description, date, time, completed, reminded FROM tasks "
            "WHERE completed=0 AND reminded=0 AND date=? AND time IS NOT NULL AND time <= ? "
            "ORDER BY time ASC",
            (today, now_str)
        )
        rows = c.fetchall()
        conn.close()
        return [
            {
                "id": r[0],
                "title": r[1],
                "description": r[2],
                "date": r[3],
                "time": r[4],
                "completed": r[5],
                "reminded": r[6]
            }
            for r in rows
        ]
    except Exception as e:
        print(f"get_pending_reminders error: {e}")
        return []


def mark_reminded(task_id):
    """UPDATE tasks SET reminded=1 WHERE id=?"""
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("UPDATE tasks SET reminded=1 WHERE id=?", (task_id,))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"mark_reminded error: {e}")


def get_all_tasks_in_month(year, month) -> list:
    """SELECT tasks WHERE date LIKE "YYYY-MM-%" Return list of dicts"""
    try:
        month_str = f"{year}-{month:02d}-%"
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(
            "SELECT id, title, description, date, time, completed, reminded FROM tasks "
            "WHERE date LIKE ? "
            "ORDER BY date ASC, time ASC",
            (month_str,)
        )
        rows = c.fetchall()
        conn.close()
        return [
            {
                "id": r[0],
                "title": r[1],
                "description": r[2],
                "date": r[3],
                "time": r[4],
                "completed": r[5],
                "reminded": r[6]
            }
            for r in rows
        ]
    except Exception as e:
        print(f"get_all_tasks_in_month error: {e}")
        return []
