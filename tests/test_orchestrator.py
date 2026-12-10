"""Tests for the citation-grounded assistant turn pipeline."""

import unittest

from src.core.orchestrator import Orchestrator, PolicyAssistant
from src.core.prompts import REFUSAL_MESSAGE
from src.models.contracts import PolicyChunk, SessionTurn
from src.rag.query_rewriter import GENERIC_LEAVE_OVERVIEW_QUERY, QueryRewriter


ANNUAL_LEAVE_CHUNK = PolicyChunk(
    doc_name="annual_leave_policy.md",
    section_id="LV-02",
    section_title="Annual leave carry-forward",
    text="Up to 10 unused annual leave days may be carried forward.",
)

ANNUAL_ENTITLEMENT_CHUNK = PolicyChunk(
    doc_name="annual_leave_policy.md",
    section_id="LV-01",
    section_title="Annual leave",
    text=(
        "Full-time employees receive 20 working days of annual leave per calendar "
        "year. Casual leave (CL) is short-notice personal use of the annual leave "
        "balance, not a separate entitlement."
    ),
)

LEAVE_POLICY_CHUNK = PolicyChunk(
    doc_name="leave_application_policy.md",
    section_id="LA-01",
    section_title="Request details and approval",
    text="Employees should submit a leave request for manager approval.",
)


class FakeMemoryStore:
    def __init__(self, history=None):
        self.history = list(history or [])

    def get_history(self, session_id):
        return list(self.history)

    def append_turn(self, session_id, role, content):
        self.history.append(SessionTurn(role=role, content=content))


class PolicyAssistantTests(unittest.TestCase):
    def test_follow_up_is_rewritten_and_prompt_is_grounded(self):
        memory = FakeMemoryStore(
            [
                SessionTurn(role="user", content="How many annual leave days?"),
                SessionTurn(role="assistant", content="The policy says 24 days."),
            ]
        )
        retrieved_queries = []
        prompts = []

        def retriever_fn(query):
            retrieved_queries.append(query)
            return [ANNUAL_LEAVE_CHUNK]

        def llm_generate(prompt):
            prompts.append(prompt)
            return (
                "Up to 10 unused annual leave days may be carried forward "
                "[annual_leave_policy.md#LV-02]"
            )

        assistant = PolicyAssistant(
            retriever_fn=retriever_fn,
            memory_store=memory,
            query_rewriter=QueryRewriter(),
            llm_generate=llm_generate,
        )
        response = assistant.handle_turn("session-1", "What about carry-forward?")

        self.assertEqual(retrieved_queries, ["annual leave carry-forward"])
        self.assertEqual(response.standalone_query, "annual leave carry-forward")
        self.assertTrue(response.grounded)
        self.assertEqual(response.citations[0].section_id, "LV-02")
        self.assertIn("assistant: The policy says 24 days.", prompts[0])
        self.assertIn("[annual_leave_policy.md#LV-02]", prompts[0])
        self.assertEqual(memory.history[-2].content, "What about carry-forward?")

    def test_out_of_scope_and_unindexed_questions_skip_retrieval(self):
        assistant = PolicyAssistant(
            retriever_fn=lambda query: self.fail("retrieval should not run"),
        )

        for query in ("What is the stock price?", "What is the relocation allowance?"):
            with self.subTest(query=query):
                response = assistant.handle_turn("session-1", query)
                self.assertEqual(response.answer, REFUSAL_MESSAGE)
                self.assertFalse(response.grounded)
                self.assertEqual(response.citations, [])

    def test_generic_leave_policy_question_reaches_retrieval(self):
        retrieved_queries = []

        def retriever_fn(query):
            retrieved_queries.append(query)
            return [LEAVE_POLICY_CHUNK]

        assistant = PolicyAssistant(
            retriever_fn=retriever_fn,
            llm_generate=lambda prompt: (
                "Employees should submit a leave request for manager approval "
                "[leave_application_policy.md#LA-01]"
            ),
        )

        response = assistant.handle_turn("session-1", "Leave policy")

        self.assertEqual(retrieved_queries, [GENERIC_LEAVE_OVERVIEW_QUERY])
        self.assertTrue(response.grounded)
        self.assertEqual(response.citations[0].section_id, "LA-01")

    def test_natural_language_query_is_normalized_before_retrieval(self):
        retrieved_queries = []
        normalizer = lambda prompt: "annual leave: unused days carried into next year"

        def retriever_fn(query):
            retrieved_queries.append(query)
            return [ANNUAL_LEAVE_CHUNK]

        assistant = PolicyAssistant(
            retriever_fn=retriever_fn,
            query_rewriter=QueryRewriter(llm_fn=normalizer),
            llm_generate=lambda prompt: (
                "Up to 10 unused annual leave days may be carried forward "
                "[annual_leave_policy.md#LV-02]"
            ),
        )

        response = assistant.handle_turn(
            "session-1", "Can I save some of my holiday days for next year?"
        )

        self.assertEqual(
            retrieved_queries, ["annual leave: unused days carried into next year"]
        )
        self.assertTrue(response.grounded)
        self.assertEqual(response.citations[0].section_id, "LV-02")

    def test_synonym_query_is_normalized_before_retrieval_without_llm(self):
        retrieved_queries = []

        def retriever_fn(query):
            retrieved_queries.append(query)
            return [ANNUAL_ENTITLEMENT_CHUNK]

        assistant = PolicyAssistant(retriever_fn=retriever_fn)

        response = assistant.handle_turn(
            "session-1", "How many casual leaves can I take at once?"
        )

        self.assertEqual(len(retrieved_queries), 1)
        self.assertIn("annual leave", retrieved_queries[0].lower())
        self.assertIn("casual leave", retrieved_queries[0].lower())
        self.assertTrue(response.grounded)
        self.assertEqual(response.citations[0].section_id, "LV-01")

    def test_llm_classified_out_of_scope_query_skips_retrieval(self):
        assistant = PolicyAssistant(
            retriever_fn=lambda query: self.fail("retrieval should not run"),
            query_rewriter=QueryRewriter(llm_fn=lambda prompt: "OUT_OF_SCOPE"),
        )

        response = assistant.handle_turn("session-1", "What is the stock price?")

        self.assertEqual(response.answer, REFUSAL_MESSAGE)
        self.assertFalse(response.grounded)

    def test_uncited_or_invalid_llm_answers_are_refused(self):
        for generated_answer in (
            "The policy allows 10 days.",
            "The policy allows 10 days [other_policy.md#X-01].",
        ):
            with self.subTest(generated_answer=generated_answer):
                assistant = PolicyAssistant(
                    retriever_fn=lambda query: [ANNUAL_LEAVE_CHUNK],
                    llm_generate=lambda prompt: generated_answer,
                )
                response = assistant.handle_turn(
                    "session-1", "How many annual leave days carry forward?"
                )
                self.assertEqual(response.answer, REFUSAL_MESSAGE)
                self.assertFalse(response.grounded)
                self.assertEqual(response.citations, [])

    def test_empty_retrieval_is_refused(self):
        assistant = PolicyAssistant(retriever_fn=lambda query: [])

        response = assistant.handle_turn("session-1", "How many annual leave days?")

        self.assertEqual(response.answer, REFUSAL_MESSAGE)
        self.assertFalse(response.grounded)
        self.assertEqual(response.retrieved_chunks, [])

    def test_empty_session_or_query_is_rejected(self):
        assistant = PolicyAssistant(
            retriever_fn=lambda query: self.fail("retrieval should not run"),
        )

        with self.assertRaisesRegex(ValueError, "session_id"):
            assistant.handle_turn(" ", "How many annual leave days?")
        with self.assertRaisesRegex(ValueError, "user_query"):
            assistant.handle_turn("session-1", " ")

    def test_without_llm_returns_a_cited_retrieved_excerpt(self):
        assistant = PolicyAssistant(retriever_fn=lambda query: [ANNUAL_LEAVE_CHUNK])

        response = assistant.handle_turn("session-1", "How many annual leave days?")

        self.assertIn("[annual_leave_policy.md#LV-02]", response.answer)
        self.assertTrue(response.grounded)
        self.assertEqual(response.citations[0].section_id, "LV-02")

    def test_orchestrator_legacy_api_remains_available(self):
        class FakeRetriever:
            def retrieve(self, query, k=4):
                self.query = query
                self.k = k
                return [ANNUAL_LEAVE_CHUNK]

        retriever = FakeRetriever()
        assistant = Orchestrator(retriever=retriever)
        response = assistant.turn("session-1", "How many annual leave days?")

        self.assertTrue(response.grounded)
        self.assertEqual(retriever.query, "How many annual leave days?")
        self.assertEqual(retriever.k, 4)


if __name__ == "__main__":
    unittest.main()
