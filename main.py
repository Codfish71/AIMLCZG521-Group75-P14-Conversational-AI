"""Application entry point for the Employee HR Policy Guide."""

from src.core.orchestrator import PolicyAssistant
from src.memory.session_store import SessionStore
from src.rag.citation_formatter import CitationFormatter
from src.rag.query_rewriter import QueryRewriter
from src.retrieval.ingest import ingest_directory
from src.retrieval.retriever import Retriever


def create_app() -> PolicyAssistant:
    chunks = ingest_directory("data/hr_policies")
    retriever = Retriever(chunks)
    return PolicyAssistant(
        retriever_fn=lambda query: retriever.retrieve(query, k=4),
        memory_store=SessionStore("data/session_store.db"),
        query_rewriter=QueryRewriter(),
        citation_formatter=CitationFormatter(),
    )


if __name__ == "__main__":
    app = create_app()
    print("HR Policy Guide ready. Run: streamlit run src/ui/app.py")
