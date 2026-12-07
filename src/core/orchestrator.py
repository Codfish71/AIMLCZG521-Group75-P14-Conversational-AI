"""End-to-end turn pipeline for retrieval-grounded responses."""

from collections.abc import Callable, Iterable

from src.models.contracts import AgentResponse, Citation, PolicyChunk, SessionTurn


class Orchestrator:
    def __init__(
        self,
        retriever,
        session_store=None,
        query_rewriter=None,
        citation_formatter=None,
        llm_generate: Callable[[str], str] | None = None,
    ):
        self.retriever = retriever
        self.session_store = session_store
        self.query_rewriter = query_rewriter
        self.citation_formatter = citation_formatter
        self.llm_generate = llm_generate

    def turn(self, session_id: str, message: str) -> AgentResponse:
        history = self._get_history(session_id)
        standalone = (
            self.query_rewriter.rewrite(message, history)
            if self.query_rewriter
            else message
        )
        chunks = list(self.retriever.retrieve(standalone, k=4))

        if not chunks:
            answer = "The provided HR policies do not specify this."
            citations = []
            grounded = False
        else:
            if self.llm_generate:
                context = (
                    self.citation_formatter.format_context(chunks)
                    if self.citation_formatter
                    else "\n\n".join(chunk.text for chunk in chunks)
                )
                answer = self.llm_generate(context)
            else:
                top = chunks[0]
                answer = f"{top.text.strip()} [{top.doc_name}#{top.section_id}]"

            citations = self._citations(chunks)
            grounded = True

        response = AgentResponse(
            answer=answer,
            citations=citations,
            grounded=grounded,
            standalone_query=standalone,
            retrieved_chunks=chunks,
        )
        self._save_turn(session_id, message, answer)
        return response

    def process_turn(self, session_id: str, message: str) -> AgentResponse:
        return self.turn(session_id, message)

    def _get_history(self, session_id: str) -> list[SessionTurn]:
        if self.session_store is None:
            return []
        get_history = getattr(self.session_store, "get_history", None)
        return list(get_history(session_id)) if get_history else []

    def _save_turn(self, session_id: str, user: str, assistant: str) -> None:
        if self.session_store is None:
            return
        add_turn = getattr(self.session_store, "add_turn", None)
        if add_turn:
            add_turn(session_id, "user", user)
            add_turn(session_id, "assistant", assistant)

    @staticmethod
    def _citations(chunks: Iterable[PolicyChunk]) -> list[Citation]:
        citations: dict[tuple[str, str], Citation] = {}
        for chunk in chunks:
            key = (chunk.doc_name, chunk.section_id)
            if key not in citations:
                citations[key] = Citation(
                    doc_name=chunk.doc_name,
                    section_id=chunk.section_id,
                    section_title=chunk.section_title,
                )
        return list(citations.values())
