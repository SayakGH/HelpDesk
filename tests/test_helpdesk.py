import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.database.db import Base, get_db
from src.main import app
from src.rag.chains.chain import build_helpdesk_agent, run_helpdesk_chat
from src.rag.ingestion.chunker import chunk_documents
from src.rag.ingestion.loader import load_documents
from src.rag.retriever.semanticRetriever import get_semantic_retriever
from src.schemas.ticketSchema import SupportTicket
from src.tools.ticketTools import create_ticket


class DeterministicEmbeddings(Embeddings):
    """Simple offline embeddings for testing Chroma retrieval."""

    def _embed(self, text: str) -> list[float]:
        lowered = text.lower()
        return [
            float(lowered.count("vpn") + lowered.count("password")),
            float(lowered.count("laptop") + lowered.count("screen")),
            float(len(lowered) % 17 + 1),
        ]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class FakeHelpdeskChatModel(BaseChatModel):
    """Deterministic tool-calling chat model for testing RAG vs ticket creation."""

    @property
    def _llm_type(self) -> str:
        return "fake-helpdesk-chat"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager=None,
        **kwargs,
    ) -> ChatResult:
        last_msg = messages[-1]

        if isinstance(last_msg, ToolMessage):
            if last_msg.name == "search_knowledge_base":
                content = f"Based on the helpdesk knowledge base:\n{last_msg.content}"
            elif last_msg.name == "create_ticket":
                content = f"I have raised your request. {last_msg.content}"
            else:
                content = str(last_msg.content)
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=content))])

        user_text = str(last_msg.content).lower()
        if "raise" in user_text or "create a ticket" in user_text or "open a ticket" in user_text:
            ai_msg = AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "call_ticket_1",
                        "name": "create_ticket",
                        "args": {
                            "description": str(last_msg.content),
                            "category": "hardware",
                        },
                    }
                ],
            )
        else:
            ai_msg = AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "call_kb_1",
                        "name": "search_knowledge_base",
                        "args": {"query": str(last_msg.content)},
                    }
                ],
            )
        return ChatResult(generations=[ChatGeneration(message=ai_msg)])


class HelpdeskAppTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self.tmpdir.name) / "test_tickets.db"
        self.engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False},
        )
        self.TestingSessionLocal = sessionmaker(
            autoflush=False,
            autocommit=False,
            bind=self.engine,
        )
        Base.metadata.create_all(bind=self.engine)

        def override_get_db():
            db = self.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()
        self.tmpdir.cleanup()

    def test_ticket_tool_persists_to_db(self):
        with patch("src.tools.ticketTools.SessionLocal", self.TestingSessionLocal):
            output = create_ticket.invoke(
                {
                    "description": "Office Wi-Fi drops every 5 minutes on floor 3",
                    "category": "network",
                }
            )
        self.assertIn("Ticket ID: 1", output)
        with self.TestingSessionLocal() as db:
            tickets = db.query(SupportTicket).all()
            self.assertEqual(len(tickets), 1)
            self.assertEqual(tickets[0].category, "network")

    def test_rag_and_ticket_agent_flow(self):
        kb_file = Path(self.tmpdir.name) / "vpn_guide.md"
        kb_file.write_text(
            "To reset your VPN password, visit https://sso.example.com/reset and verify via MFA.",
            encoding="utf-8",
        )
        docs = load_documents(str(kb_file))
        chunks = chunk_documents(docs)

        chroma_dir = str(Path(self.tmpdir.name) / "chroma")
        with patch(
            "src.rag.retriever.semanticRetriever.get_embeddings",
            return_value=DeterministicEmbeddings(),
        ):
            retriever = get_semantic_retriever(chunks=chunks, persist_directory=chroma_dir)

        agent = build_helpdesk_agent(llm=FakeHelpdeskChatModel(), retriever=retriever)

        rag_result = run_helpdesk_chat(
            message="How do I reset my VPN password?",
            agent=agent,
        )
        self.assertEqual(rag_result["tools_used"], ["search_knowledge_base"])
        self.assertIsNone(rag_result["ticket_created"])
        self.assertIn("sso.example.com/reset", rag_result["reply"])

        with patch("src.tools.ticketTools.SessionLocal", self.TestingSessionLocal):
            ticket_result = run_helpdesk_chat(
                message="Please raise a support ticket for my broken laptop screen",
                agent=agent,
            )
        self.assertEqual(ticket_result["tools_used"], ["create_ticket"])
        self.assertIsNotNone(ticket_result["ticket_created"])
        self.assertIn("Ticket ID: 1", ticket_result["ticket_created"])
        self.assertIn("Ticket ID: 1", ticket_result["reply"])

    def test_fastapi_endpoints(self):
        root_res = self.client.get("/")
        self.assertEqual(root_res.status_code, 200)

        chat_health = self.client.get("/api/chat")
        self.assertEqual(chat_health.status_code, 200)

        create_res = self.client.post(
            "/api/tickets",
            json={"description": "Cannot access internal GitLab repo", "category": "access"},
        )
        self.assertEqual(create_res.status_code, 201)
        ticket_id = create_res.json()["id"]

        list_res = self.client.get("/api/tickets")
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(len(list_res.json()["tickets"]), 1)

        with patch("src.router.chatRouter.ingest_chunks", return_value=2) as mock_ingest:
            ingest_res = self.client.post(
                "/api/ingest",
                json={"text": "Restart the router if LED is blinking red.", "source": "faq.md"},
            )
            self.assertEqual(ingest_res.status_code, 201)
            self.assertEqual(ingest_res.json(), {"chunks_ingested": 2, "source": "faq.md"})
            mock_ingest.assert_called_once()

        unauth_res = self.client.post("/api/chat", json={"message": "Hello"})
        self.assertEqual(unauth_res.status_code, 401)

        reg_alice = self.client.post(
            "/api/auth/register",
            json={"username": "alice", "password": "secret123"},
        )
        self.assertEqual(reg_alice.status_code, 201)
        alice_token = reg_alice.json()["access_token"]
        alice_headers = {"Authorization": f"Bearer {alice_token}"}

        reg_bob = self.client.post(
            "/api/auth/register",
            json={"username": "bob", "password": "secret456"},
        )
        self.assertEqual(reg_bob.status_code, 201)
        bob_headers = {"Authorization": f"Bearer {reg_bob.json()['access_token']}"}

        with patch(
            "src.router.chatRouter.run_helpdesk_chat",
            return_value={
                "reply": "Ticket ID: 2 created.",
                "tools_used": ["create_ticket"],
                "ticket_created": "Support ticket created successfully. Ticket ID: 2",
            },
        ) as mock_chat:
            chat_res = self.client.post(
                "/api/chat",
                json={"message": "Raise a ticket for printer jam"},
                headers=alice_headers,
            )
            self.assertEqual(chat_res.status_code, 200)
            self.assertEqual(chat_res.json()["tools_used"], ["create_ticket"])
            mock_chat.assert_called_once_with(
                message="Raise a ticket for printer jam",
                chat_history=[],
            )

        alice_hist = self.client.get("/api/chat/history", headers=alice_headers)
        self.assertEqual(alice_hist.status_code, 200)
        self.assertEqual(len(alice_hist.json()["messages"]), 2)
        self.assertEqual(alice_hist.json()["messages"][0]["role"], "user")
        self.assertEqual(alice_hist.json()["messages"][1]["role"], "assistant")

        bob_hist = self.client.get("/api/chat/history", headers=bob_headers)
        self.assertEqual(bob_hist.status_code, 200)
        self.assertEqual(bob_hist.json()["messages"], [])

        clear_res = self.client.delete("/api/chat/history", headers=alice_headers)
        self.assertEqual(clear_res.status_code, 200)
        self.assertEqual(
            self.client.get("/api/chat/history", headers=alice_headers).json()["messages"],
            [],
        )

        logout_res = self.client.post("/api/auth/logout", headers=alice_headers)
        self.assertEqual(logout_res.status_code, 200)
        self.assertEqual(
            self.client.get("/api/chat/history", headers=alice_headers).status_code,
            401,
        )

        del_res = self.client.delete(f"/api/tickets/{ticket_id}")
        self.assertEqual(del_res.status_code, 200)


if __name__ == "__main__":
    unittest.main()
