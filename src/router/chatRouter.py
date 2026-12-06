from fastapi import APIRouter, Depends, HTTPException, status
from langchain_core.documents import Document
from sqlalchemy.orm import Session

from src.auth.security import get_current_user
from src.database.db import get_db
from src.memory.chatMemory import add_message, clear_user_history, get_user_history
from src.models.chatModel import (
    ChatHistoryResponse,
    ChatRequest,
    ChatResponse,
    IngestRequest,
    IngestResponse,
)
from src.rag.chains.chain import run_helpdesk_chat
from src.rag.ingestion.chunker import chunk_documents
from src.rag.ingestion.loader import load_documents
from src.rag.retriever.semanticRetriever import ingest_chunks
from src.schemas.authSchema import User

router = APIRouter()


@router.get("/chat")
def root():
    return {"message": "Helpdesk API is running"}


@router.get("/chat/history", response_model=ChatHistoryResponse)
def read_chat_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return the authenticated user's conversation history from backend memory."""
    messages = get_user_history(db=db, user_id=current_user.id)
    return ChatHistoryResponse(messages=messages)


@router.delete("/chat/history")
def delete_chat_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Clear the authenticated user's conversation history from backend memory."""
    deleted = clear_user_history(db=db, user_id=current_user.id)
    return {"message": "Chat history cleared", "deleted": deleted}


@router.post("/chat", response_model=ChatResponse)
def chat_with_agent(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Chat with the helpdesk agent using backend per-user memory."""
    stored_history = get_user_history(db=db, user_id=current_user.id)
    history = [
        {"role": item["role"], "content": item["content"]}
        for item in stored_history
    ]
    try:
        result = run_helpdesk_chat(message=payload.message, chat_history=history)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Helpdesk agent unavailable: {exc}",
        ) from exc

    add_message(db=db, user_id=current_user.id, role="user", content=payload.message)
    add_message(
        db=db,
        user_id=current_user.id,
        role="assistant",
        content=result["reply"],
        tools_used=result.get("tools_used", []),
        ticket_created=result.get("ticket_created"),
    )
    return ChatResponse(**result)


@router.post("/ingest", response_model=IngestResponse, status_code=status.HTTP_201_CREATED)
def ingest_knowledge_base(payload: IngestRequest):
    """Ingest a document file (.pdf, .txt, .md) or raw text into the Chroma knowledge base."""
    if not payload.file_path and not payload.text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either 'file_path' or 'text' to ingest.",
        )

    if payload.file_path:
        try:
            docs = load_documents(payload.file_path)
            source = payload.file_path
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to read document '{payload.file_path}': {exc}",
            ) from exc
    else:
        docs = [Document(page_content=payload.text or "", metadata={"source": payload.source})]
        source = payload.source

    chunks = chunk_documents(docs)
    if not chunks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No extractable text found in document (it may be empty or scanned images).",
        )

    try:
        count = ingest_chunks(chunks)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to store document chunks: {exc}",
        ) from exc

    return IngestResponse(chunks_ingested=count, source=source)
