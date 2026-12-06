from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base,sessionmaker
from langchain_chroma import Chroma

URL = "sqlite:///./tickets.db"

engine=create_engine(
    URL,
    connect_args={"check_same_thread":False}
)

Base=declarative_base()

SessionLocal= sessionmaker(
    autoflush=False,
    autocommit=False,
    bind=engine
)

def get_db():
    db=SessionLocal()
    try:
        yield db
    finally:
        db.close()

CHROMA_PERSIST_DIR = "./chroma_db"
CHROMA_COLLECTION_NAME = "helpdesk_docs"

def get_vector_store(
    embeddings,
    persist_directory: str = CHROMA_PERSIST_DIR,
    collection_name: str = CHROMA_COLLECTION_NAME,
):
    """Load or initialize a persistent Chroma vector store."""
    return Chroma(
        collection_name=collection_name,
        embedding_function=embeddings,
        persist_directory=persist_directory,
    )

def create_vector_store(
    chunks,
    embeddings,
    persist_directory: str = CHROMA_PERSIST_DIR,
    collection_name: str = CHROMA_COLLECTION_NAME,
):
    """Create a Chroma vector store from document chunks."""
    return Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        collection_name=collection_name,
        persist_directory=persist_directory,
    )