import os
from functools import lru_cache

from langchain_core.documents import Document
from langchain_core.vectorstores import VectorStoreRetriever
from langchain_huggingface import HuggingFaceEmbeddings

from src.database.db import (
    CHROMA_PERSIST_DIR,
    create_vector_store,
    get_vector_store,
)

DEFAULT_EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "sentence-transformers/all-MiniLM-L6-v2",
)


@lru_cache(maxsize=2)
def get_embeddings(model: str = DEFAULT_EMBEDDING_MODEL) -> HuggingFaceEmbeddings:
    """Return a cached HuggingFace sentence-transformer embeddings client.

    Tries local cache first to avoid hanging on HuggingFace Hub network checks.
    """
    try:
        return HuggingFaceEmbeddings(
            model_name=model,
            model_kwargs={"local_files_only": True},
        )
    except Exception:
        return HuggingFaceEmbeddings(model_name=model)


def ingest_chunks(
    chunks: list[Document],
    embedding_model: str = DEFAULT_EMBEDDING_MODEL,
    persist_directory: str = CHROMA_PERSIST_DIR,
) -> int:
    """Add document chunks to the persistent Chroma vector store."""
    if not chunks:
        return 0
    embeddings = get_embeddings(model=embedding_model)
    vector_store = get_vector_store(
        embeddings=embeddings,
        persist_directory=persist_directory,
    )
    vector_store.add_documents(chunks)
    return len(chunks)


def get_semantic_retriever(
    chunks: list[Document] | None = None,
    k: int = 4,
    embedding_model: str = DEFAULT_EMBEDDING_MODEL,
    persist_directory: str = CHROMA_PERSIST_DIR,
) -> VectorStoreRetriever:
    """Return a Chroma similarity retriever from chunks or an existing persistent store."""
    embeddings = get_embeddings(model=embedding_model)
    if chunks:
        vector_store = create_vector_store(
            chunks=chunks,
            embeddings=embeddings,
            persist_directory=persist_directory,
        )
    else:
        vector_store = get_vector_store(
            embeddings=embeddings,
            persist_directory=persist_directory,
        )
    return vector_store.as_retriever(search_type="similarity", search_kwargs={"k": k})
