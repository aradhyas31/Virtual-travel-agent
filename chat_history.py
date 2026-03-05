"""Persist and load chat sessions for the sidebar."""
import json
import os
import uuid
from pathlib import Path

CHAT_DIR = Path(__file__).resolve().parent / "chat_history"


def _ensure_chat_dir() -> Path:
    CHAT_DIR.mkdir(exist_ok=True)
    return CHAT_DIR


def _message_to_dict(role: str, content: str) -> dict:
    return {"role": role, "content": content}


def _dict_to_message(d: dict):
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

    role, content = d.get("role", "user"), d.get("content", "")
    if role == "system":
        return SystemMessage(content=content)
    if role == "assistant":
        return AIMessage(content=content)
    return HumanMessage(content=content)


def messages_to_dicts(messages) -> list[dict]:
    """Convert LangChain message objects to list of {role, content} dicts."""
    out = []
    for m in messages:
        role = getattr(m, "type", None) or ""
        content = getattr(m, "content", str(m))
        if role == "system":
            out.append(_message_to_dict("system", content))
        elif role == "ai":
            out.append(_message_to_dict("assistant", content))
        else:
            out.append(_message_to_dict("user", content))
    return out


def load_chat_messages(chat_id: str) -> tuple[str, list]:
    """Load a chat by id. Returns (title, list of LangChain message objects)."""
    title, raw = load_chat(chat_id)
    messages = [_dict_to_message(d) for d in raw]
    return title, messages


def list_chats() -> list[dict]:
    """Return list of saved chats, each with id, title, and mtime (newest first)."""
    _ensure_chat_dir()
    chats = []
    for path in CHAT_DIR.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            chats.append({
                "id": path.stem,
                "title": data.get("title", "Chat"),
                "mtime": path.stat().st_mtime,
            })
        except (json.JSONDecodeError, OSError):
            continue
    chats.sort(key=lambda c: c["mtime"], reverse=True)
    return chats


def load_chat(chat_id: str) -> tuple[str, list]:
    """Load a chat by id. Returns (title, list of message dicts with role and content)."""
    path = CHAT_DIR / f"{chat_id}.json"
    if not path.exists():
        return "Chat", []
    data = json.loads(path.read_text(encoding="utf-8"))
    title = data.get("title", "Chat")
    messages = data.get("messages", [])
    return title, messages


def save_chat(chat_id: str, title: str, messages: list) -> None:
    """Save or update a chat. messages: list of dicts with role and content."""
    _ensure_chat_dir()
    path = CHAT_DIR / f"{chat_id}.json"
    path.write_text(
        json.dumps({"title": title, "messages": messages}, ensure_ascii=False, indent=0),
        encoding="utf-8",
    )


def create_chat_id() -> str:
    return str(uuid.uuid4())


def delete_chat(chat_id: str) -> None:
    path = CHAT_DIR / f"{chat_id}.json"
    if path.exists():
        path.unlink()
