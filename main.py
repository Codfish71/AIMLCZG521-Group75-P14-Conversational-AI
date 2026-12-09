"""Application entry point for the Employee HR Policy Guide."""

from pathlib import Path

from src.core.orchestrator import PolicyAssistant
from src.core.llm import build_gemini_generator
from src.memory.session_store import SessionStore
from src.rag.citation_formatter import CitationFormatter
from src.rag.query_rewriter import GENERIC_LEAVE_OVERVIEW_QUERY, QueryRewriter
from src.retrieval.ingest import ingest_directory
from src.retrieval.retriever import Retriever

PROJECT_ROOT = Path(__file__).resolve().parent


def create_app() -> PolicyAssistant:
    chunks = ingest_directory(PROJECT_ROOT / "data/hr_policies")
    retriever = Retriever(
        chunks,
        persist_directory=PROJECT_ROOT / "data/chroma_db",
    )

    def retrieve(query: str):
        top_k = 8 if query == GENERIC_LEAVE_OVERVIEW_QUERY else 4
        return retriever.retrieve(query, k=top_k)

    return PolicyAssistant(
        retriever_fn=retrieve,
        memory_store=SessionStore(str(PROJECT_ROOT / "data/session_store.db")),
        query_rewriter=QueryRewriter(),
        citation_formatter=CitationFormatter(),
        llm_generate=build_gemini_generator(),
    )


if __name__ == "__main__":
    app = create_app()
    print("HR Policy Guide ready. Run: streamlit run src/ui/app.py")
