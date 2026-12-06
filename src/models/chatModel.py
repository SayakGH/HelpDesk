from typing import Literal
from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, description="User message to the helpdesk agent")
    chat_history: list[ChatMessage] = Field(
        default_factory=list,
        description="Optional prior conversation turns",
    )


class ChatHistoryItem(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    tools_used: list[str] = Field(default_factory=list)
    ticket_created: str | None = None


class ChatHistoryResponse(BaseModel):
    messages: list[ChatHistoryItem] = Field(default_factory=list)


class ChatResponse(BaseModel):
    reply: str
    tools_used: list[str] = Field(default_factory=list)
    ticket_created: str | None = None


class IngestRequest(BaseModel):
    file_path: str | None = Field(
        default=None,
        description="Path to a .pdf, .txt, or .md file to ingest",
    )
    text: str | None = Field(
        default=None,
        description="Raw text content to ingest directly into the knowledge base",
    )
    source: str = Field(
        default="manual_input",
        description="Source label when ingesting raw text",
    )


class IngestResponse(BaseModel):
    chunks_ingested: int
    source: str
