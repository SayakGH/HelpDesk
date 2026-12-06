import os
from typing import Any

import httpx

DEFAULT_API_URL = os.getenv("HELPDESK_API_URL", "http://127.0.0.1:8000/api")


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def register_user(
    username: str,
    password: str,
    api_url: str = DEFAULT_API_URL,
) -> dict[str, Any]:
    """Register a new user via POST /api/auth/register."""
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(
            f"{api_url.rstrip('/')}/auth/register",
            json={"username": username, "password": password},
        )
        resp.raise_for_status()
        return resp.json()


def login_user(
    username: str,
    password: str,
    api_url: str = DEFAULT_API_URL,
) -> dict[str, Any]:
    """Authenticate a user via POST /api/auth/login."""
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(
            f"{api_url.rstrip('/')}/auth/login",
            json={"username": username, "password": password},
        )
        resp.raise_for_status()
        return resp.json()


def logout_user(token: str, api_url: str = DEFAULT_API_URL) -> None:
    """Revoke the current session token via POST /api/auth/logout."""
    with httpx.Client(timeout=15.0) as client:
        client.post(
            f"{api_url.rstrip('/')}/auth/logout",
            headers=_auth_headers(token),
        )


def get_chat_history(token: str, api_url: str = DEFAULT_API_URL) -> list[dict[str, Any]]:
    """Fetch conversation history from backend memory via GET /api/chat/history."""
    with httpx.Client(timeout=30.0) as client:
        resp = client.get(
            f"{api_url.rstrip('/')}/chat/history",
            headers=_auth_headers(token),
        )
        resp.raise_for_status()
        return resp.json().get("messages", [])


def clear_chat_history(token: str, api_url: str = DEFAULT_API_URL) -> dict[str, Any]:
    """Clear conversation history in backend memory via DELETE /api/chat/history."""
    with httpx.Client(timeout=30.0) as client:
        resp = client.delete(
            f"{api_url.rstrip('/')}/chat/history",
            headers=_auth_headers(token),
        )
        resp.raise_for_status()
        return resp.json()


def send_chat(
    message: str,
    token: str,
    api_url: str = DEFAULT_API_URL,
) -> dict[str, Any]:
    """Send a chat message to POST /api/chat (history is managed in backend memory)."""
    with httpx.Client(timeout=120.0) as client:
        resp = client.post(
            f"{api_url.rstrip('/')}/chat",
            json={"message": message},
            headers=_auth_headers(token),
        )
        resp.raise_for_status()
        return resp.json()


def get_tickets(api_url: str = DEFAULT_API_URL) -> list[dict[str, Any]]:
    """Fetch all support tickets from GET /api/tickets."""
    with httpx.Client(timeout=30.0) as client:
        resp = client.get(f"{api_url.rstrip('/')}/tickets")
        resp.raise_for_status()
        return resp.json().get("tickets", [])


def delete_ticket(ticket_id: int, api_url: str = DEFAULT_API_URL) -> dict[str, Any]:
    """Delete a support ticket via DELETE /api/tickets/{ticket_id}."""
    with httpx.Client(timeout=30.0) as client:
        resp = client.delete(f"{api_url.rstrip('/')}/tickets/{ticket_id}")
        resp.raise_for_status()
        return resp.json()


def ingest_file(file_path: str, api_url: str = DEFAULT_API_URL) -> dict[str, Any]:
    """Ingest a file path into the knowledge base via POST /api/ingest."""
    with httpx.Client(timeout=120.0) as client:
        resp = client.post(
            f"{api_url.rstrip('/')}/ingest",
            json={"file_path": file_path},
        )
        resp.raise_for_status()
        return resp.json()


def ingest_text(
    text: str,
    source: str = "manual_input",
    api_url: str = DEFAULT_API_URL,
) -> dict[str, Any]:
    """Ingest raw text into the knowledge base via POST /api/ingest."""
    with httpx.Client(timeout=120.0) as client:
        resp = client.post(
            f"{api_url.rstrip('/')}/ingest",
            json={"text": text, "source": source},
        )
        resp.raise_for_status()
        return resp.json()
