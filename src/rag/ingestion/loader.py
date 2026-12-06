from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document


def load_documents(file_path: str) -> list[Document]:
    """Load a PDF, Markdown, or text file into LangChain Document objects."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".pdf":
        loader = PyPDFLoader(str(path))
        documents = loader.load()
    elif suffix in {".txt", ".md"}:
        content = path.read_text(encoding="utf-8")
        documents = [Document(page_content=content, metadata={"source": str(path)})]
    else:
        raise ValueError(f"Unsupported file type: {suffix}. Supported: .pdf, .txt, .md")

    for doc in documents:
        doc.metadata.setdefault("source", str(path))

    return documents
