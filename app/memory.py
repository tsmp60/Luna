import threading
import datetime
import uuid
from app import database as db
from app import model as ai
from app.personality import (
    SUMMARY_PROMPT_FULL, SUMMARY_PROMPT_MEDIUM, SUMMARY_PROMPT_SHORT,
    COMPRESSION_PROMPT, ROLLING_CONTEXT_PROMPT, MEMORY_RECALL_CHECK_PROMPT
)

def count_tokens(text: str) -> int:
    """Rough token estimate good enough for Gemma."""
    return int(len(text.split()) * 1.3)


def get_context_token_limit() -> int:
    """Read user-configured limit, default 6500."""
    val = db.get_setting("context_token_limit", "6500")
    try:
        return int(val)
    except Exception:
        return 6500


def _select_summary_prompt(days_ago: int) -> str:
    if days_ago >= 30:
        return SUMMARY_PROMPT_SHORT
    if days_ago >= 7:
        return SUMMARY_PROMPT_MEDIUM
    return SUMMARY_PROMPT_FULL


def _format_messages_for_summary(messages: list) -> str:
    lines = []
    for msg in messages:
        role = "User" if msg.get("role") == "user" else "Luna"
        lines.append(f"{role}: {msg.get('content', '').strip()}")
    return "\n".join(lines)


def build_context_messages(chat_history: list, session_id: str) -> list:
    """
    If total tokens in chat_history exceed the limit, compress the oldest 30%
    of messages into a summary and replace them with a single system message.
    Uses generate_simple (NOT generate_response) to avoid streaming to UI.
    Returns the (possibly trimmed) message list.
    """
    if not ai.is_model_loaded():
        return chat_history

    limit = get_context_token_limit()
    total = sum(count_tokens(m.get("content", "")) for m in chat_history)
    if total <= limit or not chat_history:
        return chat_history

    cutoff = max(1, int(len(chat_history) * 0.3))
    old_messages = chat_history[:cutoff]
    prompt = f"{COMPRESSION_PROMPT}\n\n{_format_messages_for_summary(old_messages)}"
    summary = ai.generate_simple(prompt, max_tokens=200)

    compressed_system = {
        "role": "system",
        "content": f"[Compressed conversation summary:]\n{summary}"
    }
    return [compressed_system] + chat_history[cutoff:]


_RECALL_TRIGGERS = [
    "remember", "last time", "yesterday", "before", "you said", "we talked",
    "you told me", "i told you", "last week", "last month", "few days ago",
    "earlier", "previously", "back when", "that time", "do you recall",
    "don't you remember", "forgot", "you forgot", "remind me", "what did we",
    "what was", "who was", "when did", "day 1", "day 2", "day 3", "day 4",
    "day 5", "day 6", "day 7", "day 8", "day 9", "day 10"
]


def should_recall_memory(user_message: str) -> bool:
    """
    Lightweight heuristic check — no model call.
    Returns True only if the message contains clear past-reference keywords.
    This replaces the previous AI-based check that ran on every single message.
    """
    if not user_message:
        return False
    msg_lower = user_message.lower()
    return any(trigger in msg_lower for trigger in _RECALL_TRIGGERS)


def search_memory(query: str) -> list:
    """Search day summaries for a keyword. Returns list of dicts."""
    return db.search_summaries(query)


def inject_memory_context(query: str) -> str:
    """
    Search memory for query, format top 3 results as a context block.
    Returns a string to be injected into the system prompt for one turn.
    """
    results = search_memory(query)[:3]
    if not results:
        return ""

    lines = []
    for r in results:
        snippet = (r.get("summary") or "")[:120].replace("\n", " ")
        lines.append(f"- {r.get('day_label')}: {snippet}")
    return "[Memory recall:\n" + "\n".join(lines) + "]"


def generate_end_of_day_summary(session_id: str) -> str:
    """
    Generate a summary of the given session. Summary length depends on how
    old the session is. Saves to DB and returns the summary string.
    """
    if not ai.is_model_loaded():
        return ""

    messages = db.load_messages(session_id)
    if not messages:
        return ""

    session_date_str = db.get_session_date(session_id) or datetime.date.today().isoformat()
    try:
        session_date = datetime.date.fromisoformat(session_date_str)
    except Exception:
        session_date = datetime.date.today()

    days_ago = (datetime.date.today() - session_date).days
    summary_prompt = _select_summary_prompt(days_ago)
    conversation_text = _format_messages_for_summary(messages)
    prompt = f"{summary_prompt}\n\n{conversation_text}"

    summary = ai.generate_simple(prompt, max_tokens=300)
    day_label = db.get_session_title(session_id) or f"Day {session_id[:8]}"
    db.save_day_summary(session_id, day_label, session_date.isoformat(), summary)
    return summary


def _recompress_summaries():
    if not ai.is_model_loaded():
        return

    summaries = db.get_summaries_older_than_days(30, 0)
    for item in summaries:
        if not item.get("summary"):
            continue
        prompt = f"{COMPRESSION_PROMPT}\n\n{item['summary']}"
        compressed = ai.generate_simple(prompt, max_tokens=200)
        if compressed:
            db.update_summary_text(item["session_id"], compressed)
            db.update_compression_level(item["session_id"], item.get("compression_level", 0) + 1)


def run_weekly_recompression():
    threading.Thread(target=_recompress_summaries, daemon=True).start()


def check_and_rollover_day(current_session_id, on_new_day_callback=None):
    today = datetime.date.today()
    last_active_date = db.get_setting("last_active_date", today.isoformat())
    try:
        last_date = datetime.date.fromisoformat(last_active_date)
    except Exception:
        last_date = today

    if today > last_date:
        db.set_setting("last_active_date", today.isoformat())
        new_session_id = str(uuid.uuid4())
        existing_count = len(db.get_all_sessions())
        day_num = existing_count + 1
        day_label = f"Day {day_num} ({today.isoformat()})"
        if on_new_day_callback:
            on_new_day_callback(new_session_id, day_label)
