"""Unit tests for session memory, query rewriting and citation formatting.
Owner: Saiprasad Mundhe. Uses mock PolicyChunks, so no retriever/LLM needed.
Run from repo root:  python -m pytest tests/test_memory_rag.py -v
"""
import pytest

from src.memory.session_store import SessionStore
from src.models.contracts import PolicyChunk, SessionTurn
from src.rag.citation_formatter import CitationFormatter, format_grounded_context
from src.rag.query_rewriter import QueryRewriter, rewrite_query

MOCK_CHUNKS = [
    PolicyChunk(doc_name="leave_policy.md", section_id="Section 1.4",
                section_title="Leave Carry-Forward",
                text="Up to 10 unused annual leave days may be carried forward.", score=0.91),
    PolicyChunk(doc_name="leave_policy.md", section_id="Section 1.1",
                section_title="Annual Leave",
                text="Employees get 24 days of annual leave per year.", score=0.74),
]


def turns(*pairs):
    return [SessionTurn(role=r, content=c) for r, c in pairs]


@pytest.fixture
def store():
    s = SessionStore(db_path=":memory:", window=4)
    yield s
    s.close()


# ---------------- Session store ----------------
def test_add_and_get_history_in_order(store):
    store.add_turn("s1", "user", "How many annual leaves do I get?")
    store.add_turn("s1", "assistant", "24 days.")
    history = store.get_history("s1")
    assert [t.role for t in history] == ["user", "assistant"]
    assert all(isinstance(t, SessionTurn) for t in history)


def test_sliding_window_keeps_latest_turns(store):
    for i in range(6):
        store.add_turn("s1", "user", f"q{i}")
    assert [t.content for t in store.get_history("s1")] == ["q2", "q3", "q4", "q5"]
    assert len(store.get_full_history("s1")) == 6


def test_sessions_are_isolated_and_clearable(store):
    store.add_turn("a", "user", "hello")
    store.add_turn("b", "user", "hi")
    assert store.clear_session("a") == 1
    assert store.get_history("a") == []
    assert len(store.get_history("b")) == 1


def test_invalid_role_and_empty_session_rejected(store):
    with pytest.raises(Exception):
        store.add_turn("s1", "system", "x")
    with pytest.raises(ValueError):
        store.add_turn("  ", "user", "x")


def test_history_persists_across_restart(tmp_path):
    db = str(tmp_path / "sessions.db")
    s1 = SessionStore(db_path=db)
    s1.add_turn("s1", "user", "sick leave rules?")
    s1.close()
    s2 = SessionStore(db_path=db)
    assert s2.get_history("s1")[0].content == "sick leave rules?"
    s2.close()


# ---------------- Query rewriter ----------------
def test_what_about_follow_up_uses_previous_topic():
    history = turns(("user", "How many annual leaves am I entitled to?"),
                    ("assistant", "24 days per year."))
    assert QueryRewriter().rewrite("What about carry-forward?", history) == "annual leave carry-forward"


def test_pronoun_follow_up_gets_topic_appended():
    history = turns(("user", "Tell me about sick leave"), ("assistant", "12 days."))
    out = rewrite_query("Can I encash those?", history)
    assert "sick leave" in out


def test_standalone_query_is_not_changed():
    history = turns(("user", "Tell me about sick leave"))
    q = "What is the health insurance coverage limit?"
    assert QueryRewriter().rewrite(q, history) == q


def test_no_history_returns_query_unchanged():
    assert QueryRewriter().rewrite("What about carry-forward?", []) == "What about carry-forward?"


def test_topic_switch_uses_latest_topic():
    history = turns(("user", "annual leave policy?"), ("assistant", "..."),
                    ("user", "What is the maternity leave duration?"), ("assistant", "..."))
    assert QueryRewriter().rewrite("What about eligibility?", history) == "parental leave eligibility"


def test_llm_failure_falls_back_to_rules():
    def broken_llm(prompt):
        raise RuntimeError("API down")
    history = turns(("user", "How many annual leaves do I get?"))
    assert QueryRewriter(llm_fn=broken_llm).rewrite("What about carry-forward?", history) == "annual leave carry-forward"


def test_llm_result_used_when_available():
    history = turns(("user", "annual leave?"))
    rw = QueryRewriter(llm_fn=lambda p: "Annual leave carry-forward rules")
    assert rw.rewrite("What about carry-forward?", history) == "Annual leave carry-forward rules"


# ---------------- Citation formatter ----------------
def test_format_context_has_numbered_sources():
    ctx = CitationFormatter().format_context(MOCK_CHUNKS)
    assert ctx.startswith("[1] Source: leave_policy.md — Section 1.4: Leave Carry-Forward")
    assert "[leave_policy.md#Section 1.1]" in ctx
    assert format_grounded_context(MOCK_CHUNKS) == ctx


def test_empty_and_duplicate_chunks_removed():
    dup = MOCK_CHUNKS[0]
    empty = PolicyChunk(doc_name="x.md", section_id="S1", section_title="t", text="   ")
    assert len(CitationFormatter().clean_chunks([dup, dup, empty])) == 1


def test_max_chars_limits_context_but_keeps_top_chunk():
    ctx = CitationFormatter(max_chars=10).format_context(MOCK_CHUNKS)
    assert "[1]" in ctx and "[2]" not in ctx


def test_validate_answer_accepts_retrieved_citation():
    result = CitationFormatter().validate_answer(
        "You can carry forward 10 days [leave_policy.md#Section 1.4]", MOCK_CHUNKS)
    assert result["is_valid"] is True


def test_validate_answer_flags_hallucinated_citation():
    result = CitationFormatter().validate_answer(
        "Stock options vest in 4 years [equity_policy.md#Section 9.9]", MOCK_CHUNKS)
    assert result["is_valid"] is False
    assert result["invalid_citations"] == ["equity_policy.md#Section 9.9"]


def test_validate_answer_flags_missing_citation():
    assert CitationFormatter().validate_answer("You get 24 days.", MOCK_CHUNKS)["has_citation"] is False


# ---------------- Integration with Prathamesh's orchestrator ----------------
def test_works_with_orchestrator(store):
    from src.core.orchestrator import Orchestrator

    class MockRetriever:
        def __init__(self):
            self.queries = []
        def retrieve(self, query, k=4):
            self.queries.append(query)
            return MOCK_CHUNKS

    retriever = MockRetriever()
    bot = Orchestrator(retriever=retriever, session_store=store,
                       query_rewriter=QueryRewriter(), citation_formatter=CitationFormatter())
    bot.turn("demo", "How many annual leaves do I get?")
    resp = bot.turn("demo", "What about carry-forward?")
    assert retriever.queries[-1] == "annual leave carry-forward"
    assert resp.standalone_query == "annual leave carry-forward"
    assert len(store.get_history("demo")) == 4
