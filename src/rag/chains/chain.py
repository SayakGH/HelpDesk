import os
from typing import Any

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.vectorstores import VectorStoreRetriever
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_ollama import ChatOllama

from src.rag.retriever.semanticRetriever import get_semantic_retriever
from src.tools.ticketTools import create_ticket

load_dotenv()

HELPDESK_AGENT_SYSTEM_PROMPT = (
    "You are a helpful, accurate customer support and helpdesk assistant.\n"
    "- For questions about policies, troubleshooting, VPN, passwords, software, or IT procedures, "
    "ALWAYS call `search_knowledge_base` first and answer using the retrieved context.\n"
    "- Only call `create_ticket` when the user explicitly asks to raise, create, open, or submit "
    "a support ticket or request.\n"
    "- Never invent ticket IDs, URLs, or procedures not supported by tool outputs.\n"
    "- Keep responses clear and concise."
)


def get_llm() -> BaseChatModel:
    """Return the configured chat model (Google Gemini by default, or Ollama)."""
    provider = os.getenv("LLM_PROVIDER", "google").strip().lower()
    if provider == "ollama":
        return ChatOllama(
            model=os.getenv("OLLAMA_MODEL", "llama3.2"),
            temperature=0,
        )

    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GOOGLE_API_KEY is not set. Add it to .env or set LLM_PROVIDER=ollama."
        )
    return ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        google_api_key=api_key,
        temperature=0,
    )


def _make_search_tool(retriever: VectorStoreRetriever):
    """Create a knowledge-base search tool bound to the given retriever."""

    @tool
    def search_knowledge_base(query: str) -> str:
        """Search the helpdesk knowledge base for troubleshooting steps, policies, and guides."""
        docs = retriever.invoke(query)
        if not docs:
            return "No relevant documents found in the helpdesk knowledge base."
        formatted = []
        for idx, doc in enumerate(docs, start=1):
            source = doc.metadata.get("source", "unknown")
            formatted.append(f"[{idx}] (source: {source})\n{doc.page_content}")
        return "\n\n".join(formatted)

    return search_knowledge_base


def build_helpdesk_agent(
    llm: BaseChatModel | None = None,
    retriever: VectorStoreRetriever | None = None,
):
    """Build the LangChain helpdesk agent with RAG search and ticket creation tools."""
    resolved_llm = llm or get_llm()
    resolved_retriever = retriever or get_semantic_retriever()
    search_tool = _make_search_tool(resolved_retriever)
    return create_agent(
        model=resolved_llm,
        tools=[search_tool, create_ticket],
        system_prompt=HELPDESK_AGENT_SYSTEM_PROMPT,
    )


def _extract_text(content: Any) -> str:
    """Normalize string or structured block message content into plain text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
            else:
                parts.append(str(item))
        return "".join(parts)
    return str(content)


def _to_langchain_messages(
    message: str,
    chat_history: list[dict[str, str]] | None = None,
) -> list[BaseMessage]:
    """Convert chat history dicts and the current user message into LangChain messages."""
    messages: list[BaseMessage] = []
    for item in chat_history or []:
        role = item.get("role")
        content = item.get("content", "")
        if role == "user":
            messages.append(HumanMessage(content=content))
        elif role == "assistant":
            messages.append(AIMessage(content=content))
    messages.append(HumanMessage(content=message))
    return messages


def run_helpdesk_chat(
    message: str,
    chat_history: list[dict[str, str]] | None = None,
    agent=None,
) -> dict[str, Any]:
    """Run one turn of the helpdesk agent and return reply, tools_used, and ticket_created."""
    active_agent = agent or build_helpdesk_agent()
    input_messages = _to_langchain_messages(message=message, chat_history=chat_history)
    result = active_agent.invoke({"messages": input_messages})

    all_messages: list[BaseMessage] = result.get("messages", [])
    new_messages = all_messages[len(input_messages) :]

    tools_used: list[str] = []
    ticket_created: str | None = None
    reply = ""

    for msg in new_messages:
        if isinstance(msg, ToolMessage) and msg.name:
            tools_used.append(msg.name)
            if msg.name == "create_ticket":
                ticket_created = _extract_text(msg.content)
        elif isinstance(msg, AIMessage) and msg.content:
            reply = _extract_text(msg.content)

    return {
        "reply": reply,
        "tools_used": tools_used,
        "ticket_created": ticket_created,
    }
