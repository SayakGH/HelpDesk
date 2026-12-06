import json
from typing import Any

from sqlalchemy.orm import Session

from src.schemas.memorySchema import ChatMemoryMessage


def get_user_history(
    db: Session,
    user_id: int,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Return the most recent conversation messages for a user in chronological order."""
    rows = (
        db.query(ChatMemoryMessage)
        .filter(ChatMemoryMessage.user_id == user_id)
        .order_by(ChatMemoryMessage.id.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()

    history: list[dict[str, Any]] = []
    for row in rows:
        tools: list[str] = []
        if row.tools_used:
            try:
                tools = json.loads(row.tools_used)
            except json.JSONDecodeError:
                tools = []
        history.append(
            {
                "id": row.id,
                "role": row.role,
                "content": row.content,
                "tools_used": tools,
                "ticket_created": row.ticket_created,
            }
        )
    return history


def add_message(
    db: Session,
    user_id: int,
    role: str,
    content: str,
    tools_used: list[str] | None = None,
    ticket_created: str | None = None,
) -> ChatMemoryMessage:
    """Persist a single user or assistant message in backend memory."""
    entry = ChatMemoryMessage(
        user_id=user_id,
        role=role,
        content=content,
        tools_used=json.dumps(tools_used or []),
        ticket_created=ticket_created,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def clear_user_history(db: Session, user_id: int) -> int:
    """Delete all stored conversation messages for a user."""
    deleted = (
        db.query(ChatMemoryMessage)
        .filter(ChatMemoryMessage.user_id == user_id)
        .delete()
    )
    db.commit()
    return deleted
