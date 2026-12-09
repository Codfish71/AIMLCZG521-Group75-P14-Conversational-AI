"""End-to-end turn pipeline for retrieval-grounded responses."""

from collections.abc import Callable, Iterable, Sequence
from typing import Protocol

from src.core.prompts import GROUNDING_PROMPT, REFUSAL_MESSAGE, SYSTEM_PROMPT
from src.models.contracts import AgentResponse, Citation, PolicyChunk, SessionTurn
from src.rag.citation_formatter import CitationFormatter
from src.rag.query_rewriter import QueryRewriter, find_topic


class MemoryStore(Protocol):
    def get_history(self, session_id: str) -> list[SessionTurn]: ...

    def append_turn(self, session_id: str, role: str, content: str) -> None: ...


class Retriever(Protocol):
    def retrieve(self, query: str, k: int = 4) -> Iterable[PolicyChunk]: ...


class QueryRewriterProtocol(Protocol):
    def rewrite(self, message: str, history: Sequence[SessionTurn]) -> str: ...


class CitationFormatterProtocol(Protocol):
    def clean_chunks(self, chunks: Sequence[PolicyChunk]) -> list[PolicyChunk]: ...

    def format_context(self, chunks: Sequence[PolicyChunk]) -> str: ...

    def validate_answer(
        self, answer: str, chunks: Sequence[PolicyChunk]
    ) -> dict[str, object]: ...


RetrieverFn = Callable[[str], Iterable[PolicyChunk]]
LLMGenerateFn = Callable[[str], str]


class PolicyAssistant:
    """Orchestrate one policy question using injected retrieval and memory."""

    def __init__(
        self,
        retriever_fn: RetrieverFn,
        memory_store: MemoryStore | None = None,
        query_rewriter: QueryRewriterProtocol | None = None,
        citation_formatter: CitationFormatterProtocol | None = None,
        llm_generate: LLMGenerateFn | None = None,
    ) -> None:
        self.retriever_fn = retriever_fn
        self.memory_store = memory_store
        self.query_rewriter = query_rewriter or QueryRewriter()
        self.citation_formatter = citation_formatter or CitationFormatter()
        self.llm_generate = llm_generate

    def handle_turn(self, session_id: str, user_query: str) -> AgentResponse:
        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError("session_id must be a non-empty string")
        if not isinstance(user_query, str) or not user_query.strip():
            raise ValueError("user_query must be a non-empty string")

        history = (
            self.memory_store.get_history(session_id)
            if self.memory_store is not None
            else []
        )
        standalone_query = self.query_rewriter.rewrite(user_query, history)

        if not find_topic(standalone_query):
            return self._finish(
                session_id,
                user_query,
                REFUSAL_MESSAGE,
                standalone_query,
                [],
                grounded=False,
            )

        chunks = self.citation_formatter.clean_chunks(
            list(self.retriever_fn(standalone_query))
        )
        context = self.citation_formatter.format_context(chunks)
        if not chunks or not context:
            return self._finish(
                session_id,
                user_query,
                REFUSAL_MESSAGE,
                standalone_query,
                chunks,
                grounded=False,
            )

        if self.llm_generate is None:
            top = chunks[0]
            answer = f"{top.text.strip()} [{top.doc_name}#{top.section_id}]"
        else:
            answer = self.llm_generate(
                self._build_prompt(history, standalone_query, context)
            ).strip()
            if answer == REFUSAL_MESSAGE:
                return self._finish(
                    session_id,
                    user_query,
                    REFUSAL_MESSAGE,
                    standalone_query,
                    chunks,
                    grounded=False,
                )
            validation = self.citation_formatter.validate_answer(answer, chunks)
            if not validation.get("is_valid", False):
                return self._finish(
                    session_id,
                    user_query,
                    REFUSAL_MESSAGE,
                    standalone_query,
                    chunks,
                    grounded=False,
                )

        return self._finish(
            session_id,
            user_query,
            answer,
            standalone_query,
            chunks,
            grounded=True,
        )

    def _build_prompt(
        self,
        history: Sequence[SessionTurn],
        query: str,
        context: str,
    ) -> str:
        formatted_history = "\n".join(
            f"{turn.role}: {turn.content}" for turn in history
        )
        return GROUNDING_PROMPT.format(
            system=SYSTEM_PROMPT,
            history=formatted_history or "(no previous conversation)",
            query=query,
            context=context,
        )

    def _finish(
        self,
        session_id: str,
        user_query: str,
        answer: str,
        standalone_query: str,
        chunks: list[PolicyChunk],
        *,
        grounded: bool,
    ) -> AgentResponse:
        if self.memory_store is not None:
            self.memory_store.append_turn(session_id, "user", user_query)
            self.memory_store.append_turn(session_id, "assistant", answer)
        return AgentResponse(
            answer=answer,
            citations=self._citations(chunks) if grounded else [],
            grounded=grounded,
            standalone_query=standalone_query,
            retrieved_chunks=chunks,
        )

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


class Orchestrator(PolicyAssistant):
    """Compatibility adapter for the existing Retriever-based application."""

    def __init__(
        self,
        retriever: Retriever,
        session_store: MemoryStore | None = None,
        query_rewriter: QueryRewriterProtocol | None = None,
        citation_formatter: CitationFormatterProtocol | None = None,
        llm_generate: LLMGenerateFn | None = None,
    ) -> None:
        super().__init__(
            retriever_fn=lambda query: retriever.retrieve(query, k=4),
            memory_store=session_store,
            query_rewriter=query_rewriter,
            citation_formatter=citation_formatter,
            llm_generate=llm_generate,
        )

    def turn(self, session_id: str, message: str) -> AgentResponse:
        return self.handle_turn(session_id, message)

    def process_turn(self, session_id: str, message: str) -> AgentResponse:
        return self.handle_turn(session_id, message)
