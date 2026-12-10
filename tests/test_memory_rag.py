"""Unit tests for session memory, query rewriting and citation formatting.
Owner: Saiprasad Mundhe. Uses mock PolicyChunks, so no retriever/LLM needed.
Mock chunks use real section IDs from data/hr_policies/ (handover mapping).
Run from repo root:  python -m pytest tests/test_memory_rag.py -v
"""
import pytest

from src.memory.session_store import SessionStore
from src.models.contracts import PolicyChunk, SessionTurn
from src.rag.citation_formatter import CitationFormatter, format_grounded_context
from src.rag.query_rewriter import (
    GENERIC_LEAVE_OVERVIEW_QUERY,
    QueryRewriter,
    expand_hr_synonyms,
    find_topic,
    rewrite_query,
)

MOCK_CHUNKS = [
    PolicyChunk(doc_name="annual_leave_policy.md", section_id="LV-02",
                section_title="Annual leave carry-forward",
                text="Up to 10 unused annual leave days may be carried forward.", score=0.91),
    PolicyChunk(doc_name="annual_leave_policy.md", section_id="LV-01",
                section_title="Annual leave",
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
    out = rewrite_query("Can I carry those forward?", history)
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


@pytest.mark.parametrize("first_question, follow_up, expected_topic", [
    ("How much is the learning allowance?", "What about unused balance?", "learning and development"),
    ("Do I need approval for business travel?", "What about hotel limits?", "travel expense"),
    ("How many days of bereavement leave do I get?", "What about approval?", "special leave"),
    ("How do I apply for leave?", "What about overlapping requests?", "leave application"),
    ("What happens if I work on a public holiday?", "What about usage rules?", "public holidays"),
    ("Is overtime paid?", "What about approval?", "working hours"),
    ("Is there a wellness benefit?", "What about documentation?", "wellness benefit"),
    ("Can I take leave if I adopt a child?", "What about eligibility?", "parental leave"),
    ("Can I work from home?", "What about security?", "remote work"),
    ("How do I file an insurance claim?", "What about enrollment changes?", "health insurance"),
])
def test_follow_ups_resolve_for_all_corpus_topics(first_question, follow_up, expected_topic):
    history = turns(("user", first_question), ("assistant", "..."))
    assert QueryRewriter().rewrite(follow_up, history).startswith(expected_topic)


def test_specific_leave_type_wins_over_leave_application():
    assert find_topic("How do I submit a parental leave request?") == "parental leave"
    assert find_topic("Can I get compensatory leave?") == "public holidays"


@pytest.mark.parametrize(("query", "expected_topic"), [
    ("Casual leave", "annual leave"),
    ("How many PTO days can I carry forward?", "annual leave"),
    ("Can I save my holiday days for next year?", "annual leave"),
    ("How many sick days do I get?", "sick leave"),
    ("What is the public holiday calendar?", "public holidays"),
])
def test_synonyms_match_the_most_specific_policy_topic(query, expected_topic):
    assert find_topic(query) == expected_topic
    rewritten = QueryRewriter().rewrite(query, [])
    assert rewritten.startswith(f"{expected_topic}:")
    assert query in rewritten


@pytest.mark.parametrize(("query", "expanded_term"), [
    ("Casual leave", "annual leave casual leave CL"),
    ("How many casual leaves can I take?", "annual leave casual leave CL"),
    ("CL", "annual leave casual leave CL"),
    ("EL", "annual leave earned leave EL"),
    ("PTO", "annual leave paid time off PTO"),
])
def test_hr_synonyms_are_expanded_with_word_boundaries(query, expanded_term):
    assert expanded_term in expand_hr_synonyms(query)


def test_hr_synonym_expansion_does_not_match_inside_other_words():
    assert expand_hr_synonyms("Please explain employee claims") == (
        "Please explain employee claims"
    )


def test_known_synonym_overrides_llm_out_of_scope_result():
    for model_result in ("OUT_OF_SCOPE", "public holidays: casual leave"):
        rewriter = QueryRewriter(llm_fn=lambda prompt: model_result)
        rewritten = rewriter.rewrite("Casual leave", [])
        assert rewritten.startswith("annual leave:")
        assert "casual leave cl" in rewritten.lower()


def test_generic_leave_policy_matches_leave_application():
    assert find_topic("Leave policy") == "leave application"
    assert find_topic("Tell me more about Leave policy") == "leave application"
    assert QueryRewriter().rewrite("Leave policy", []) == GENERIC_LEAVE_OVERVIEW_QUERY
    assert (
        QueryRewriter().rewrite("Tell me more about Leave policy", [])
        == GENERIC_LEAVE_OVERVIEW_QUERY
    )


def test_unsupported_topic_is_not_steered():
    # Corpus has no relocation policy; the rewriter must not invent a topic.
    history = turns(("user", "Is there a relocation allowance?"))
    assert QueryRewriter().rewrite("What about the amount?", history) == "What about the amount?"


def test_llm_failure_falls_back_to_rules():
    def broken_llm(prompt):
        raise RuntimeError("API down")
    history = turns(("user", "How many annual leaves do I get?"))
    assert QueryRewriter(llm_fn=broken_llm).rewrite("What about carry-forward?", history) == "annual leave carry-forward"


def test_llm_result_used_when_available():
    history = turns(("user", "annual leave?"))
    rw = QueryRewriter(llm_fn=lambda p: "Annual leave carry-forward rules")
    assert rw.rewrite("What about carry-forward?", history) == "Annual leave carry-forward rules"


def test_llm_normalizes_natural_language_without_history():
    prompts = []

    def normalize(prompt):
        prompts.append(prompt)
        return "remote work: working from home eligibility"

    result = QueryRewriter(llm_fn=normalize).rewrite(
        "Can I do my job from home a few days a week?", []
    )

    assert result == "remote work: working from home eligibility"
    assert "Understand natural-language paraphrases" in prompts[0]
    assert "remote work" in prompts[0]
    assert "pto" in prompts[0].lower()
    assert "Treat \"casual leave\" (CL) as short-notice use of the annual leave balance" in prompts[0]


def test_llm_marks_out_of_scope_query_for_refusal():
    rw = QueryRewriter(llm_fn=lambda prompt: "OUT_OF_SCOPE")

    assert rw.rewrite("What is the stock price?", []) == "OUT_OF_SCOPE"


def test_llm_unknown_topic_result_falls_back_to_original_query():
    query = "What is the relocation allowance?"
    rw = QueryRewriter(llm_fn=lambda prompt: "relocation: allowance rules")

    assert rw.rewrite(query, []) == query


# ---------------- Citation formatter ----------------
def test_format_context_has_numbered_sources():
    ctx = CitationFormatter().format_context(MOCK_CHUNKS)
    assert ctx.startswith("[1] Source: annual_leave_policy.md — LV-02: Annual leave carry-forward")
    assert "[annual_leave_policy.md#LV-01]" in ctx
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
        "You can carry forward 10 days [annual_leave_policy.md#LV-02]", MOCK_CHUNKS)
    assert result["is_valid"] is True


def test_validate_answer_flags_hallucinated_citation():
    result = CitationFormatter().validate_answer(
        "Relocation is paid [relocation_policy.md#RL-01]", MOCK_CHUNKS)
    assert result["is_valid"] is False
    assert result["invalid_citations"] == ["relocation_policy.md#RL-01"]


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
