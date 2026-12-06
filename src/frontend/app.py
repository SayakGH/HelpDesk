from pathlib import Path
import sys

import httpx
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.frontend.api_client import (
    DEFAULT_API_URL,
    clear_chat_history,
    delete_ticket,
    get_chat_history,
    get_tickets,
    ingest_file,
    ingest_text,
    login_user,
    logout_user,
    register_user,
    send_chat,
)

KNOWLEDGEBASE_DIR = PROJECT_ROOT / "knowledgebase"
SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}


def _format_http_error(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        try:
            detail = exc.response.json().get("detail", exc.response.text)
        except Exception:
            detail = exc.response.text
        return f"API error ({exc.response.status_code}): {detail}"
    return f"Connection error: {exc}"


def render_auth_page(api_url: str) -> None:
    st.title("Helpdesk Assistant")
    st.caption("Sign in or create an account. Your conversation memory is stored securely on the backend.")

    tab_login, tab_register = st.tabs(["Login", "Register"])

    with tab_login:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", type="primary")
        if submitted:
            try:
                res = login_user(username=username, password=password, api_url=api_url)
                st.session_state["auth_token"] = res["access_token"]
                st.session_state["username"] = res["username"]
                st.rerun()
            except Exception as exc:
                st.error(_format_http_error(exc))

    with tab_register:
        with st.form("register_form"):
            new_user = st.text_input("Choose Username (min 3 chars)")
            new_pass = st.text_input("Choose Password (min 4 chars)", type="password")
            submitted = st.form_submit_button("Create Account", type="primary")
        if submitted:
            try:
                res = register_user(username=new_user, password=new_pass, api_url=api_url)
                st.session_state["auth_token"] = res["access_token"]
                st.session_state["username"] = res["username"]
                st.rerun()
            except Exception as exc:
                st.error(_format_http_error(exc))


def render_chat_page(api_url: str, token: str) -> None:
    st.header("Helpdesk Chat")
    st.caption(
        "Ask questions answered from the knowledge base, or explicitly ask to raise a support ticket. "
        "Conversation memory is loaded from the backend."
    )

    try:
        messages = get_chat_history(token=token, api_url=api_url)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 401:
            st.session_state.pop("auth_token", None)
            st.session_state.pop("username", None)
            st.rerun()
        st.error(_format_http_error(exc))
        return
    except Exception as exc:
        st.error(_format_http_error(exc))
        return

    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("tools_used"):
                st.caption(f"Tools used: {', '.join(msg['tools_used'])}")
            if msg.get("ticket_created"):
                st.success(msg["ticket_created"])

    prompt = st.chat_input("Ask a support question or ask to raise a ticket...")
    if not prompt:
        return

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                send_chat(message=prompt, token=token, api_url=api_url)
            except Exception as exc:
                st.error(_format_http_error(exc))
                return
    st.rerun()


def render_tickets_page(api_url: str) -> None:
    st.header("Support Tickets")
    col_refresh, _ = st.columns([1, 5])
    with col_refresh:
        if st.button("Refresh Tickets"):
            st.rerun()

    try:
        tickets = get_tickets(api_url=api_url)
    except Exception as exc:
        st.error(_format_http_error(exc))
        return

    if not tickets:
        st.info("No support tickets found.")
        return

    for ticket in tickets:
        with st.container(border=True):
            c1, c2, c3 = st.columns([1, 5, 1])
            c1.markdown(f"**#{ticket['id']}**  \n`{ticket['category']}`")
            c2.write(ticket["description"])
            if c3.button("Delete", key=f"del_ticket_{ticket['id']}", type="secondary"):
                try:
                    delete_ticket(ticket_id=ticket["id"], api_url=api_url)
                    st.success(f"Deleted ticket #{ticket['id']}")
                    st.rerun()
                except Exception as exc:
                    st.error(_format_http_error(exc))


def render_knowledgebase_page(api_url: str) -> None:
    st.header("Knowledge Base Ingestion")
    KNOWLEDGEBASE_DIR.mkdir(parents=True, exist_ok=True)

    st.subheader("Upload Document to `knowledgebase/`")
    uploaded = st.file_uploader(
        "Upload a .pdf, .txt, or .md file",
        type=["pdf", "txt", "md"],
    )
    if uploaded is not None:
        dest = KNOWLEDGEBASE_DIR / uploaded.name
        if st.button("Save & Ingest Uploaded File", type="primary"):
            dest.write_bytes(uploaded.getbuffer())
            with st.spinner(f"Ingesting {uploaded.name}..."):
                try:
                    res = ingest_file(str(dest), api_url=api_url)
                    st.success(
                        f"Saved to `knowledgebase/{uploaded.name}` and ingested "
                        f"{res['chunks_ingested']} chunks."
                    )
                except Exception as exc:
                    st.error(_format_http_error(exc))

    st.divider()
    st.subheader("Available Files in `knowledgebase/`")
    files = sorted(
        p for p in KNOWLEDGEBASE_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )

    if not files:
        st.info("No documents in `knowledgebase/` yet.")
    else:
        for file_path in files:
            col_name, col_btn = st.columns([4, 1])
            col_name.markdown(f"- `{file_path.name}` ({file_path.stat().st_size} bytes)")
            if col_btn.button("Ingest", key=f"ingest_{file_path.name}"):
                with st.spinner(f"Ingesting {file_path.name}..."):
                    try:
                        res = ingest_file(str(file_path), api_url=api_url)
                        st.success(
                            f"Ingested `{file_path.name}` ({res['chunks_ingested']} chunks)."
                        )
                    except Exception as exc:
                        st.error(_format_http_error(exc))

        if st.button("Ingest All Knowledge Base Files"):
            total_chunks = 0
            for file_path in files:
                try:
                    res = ingest_file(str(file_path), api_url=api_url)
                    total_chunks += res["chunks_ingested"]
                except Exception as exc:
                    st.error(f"Failed on {file_path.name}: {_format_http_error(exc)}")
                    return
            st.success(f"Ingested {len(files)} files ({total_chunks} total chunks).")

    st.divider()
    st.subheader("Quick Text Note")
    note_name = st.text_input("Filename (saved in knowledgebase/)", value="custom_note.md")
    note_text = st.text_area("Content", height=120)
    if st.button("Save & Ingest Text") and note_text.strip():
        safe_name = Path(note_name.strip() or "custom_note.md").name
        if Path(safe_name).suffix.lower() not in {".txt", ".md"}:
            safe_name += ".md"
        dest = KNOWLEDGEBASE_DIR / safe_name
        dest.write_text(note_text, encoding="utf-8")
        try:
            res = ingest_text(text=note_text, source=str(dest), api_url=api_url)
            st.success(f"Saved `{safe_name}` and ingested {res['chunks_ingested']} chunks.")
        except Exception as exc:
            st.error(_format_http_error(exc))


def main() -> None:
    st.set_page_config(page_title="Helpdesk Assistant", layout="wide")

    with st.sidebar:
        st.title("Helpdesk UI")
        api_url = st.text_input("FastAPI Base URL", value=DEFAULT_API_URL)

    token = st.session_state.get("auth_token")
    if not token:
        render_auth_page(api_url)
        return

    with st.sidebar:
        st.markdown(f"Signed in as **{st.session_state.get('username', 'user')}**")
        page = st.radio(
            "Navigation",
            options=["Chat", "Tickets", "Knowledge Base"],
        )
        if page == "Chat" and st.button("Clear Chat History"):
            try:
                clear_chat_history(token=token, api_url=api_url)
                st.rerun()
            except Exception as exc:
                st.error(_format_http_error(exc))
        if st.button("Logout"):
            try:
                logout_user(token=token, api_url=api_url)
            except Exception:
                pass
            st.session_state.pop("auth_token", None)
            st.session_state.pop("username", None)
            st.rerun()

    if page == "Chat":
        render_chat_page(api_url, token)
    elif page == "Tickets":
        render_tickets_page(api_url)
    else:
        render_knowledgebase_page(api_url)


if __name__ == "__main__":
    main()
