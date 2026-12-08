"""Focused tests for policy ingestion and ChromaDB retrieval."""

import tempfile
import unittest
from pathlib import Path

import chromadb

from src.models.contracts import PolicyChunk
from src.retrieval.ingest import ingest_directory
from src.retrieval.retriever import Retriever, build_index


class PolicyIngestionTests(unittest.TestCase):
    def test_ingests_all_policy_sections_with_document_metadata(self) -> None:
        chunks = ingest_directory("data/hr_policies")

        self.assertEqual(len(chunks), 48)
        annual_leave = next(chunk for chunk in chunks if chunk.section_id == "LV-02")
        self.assertEqual(annual_leave.doc_name, "Annual Leave Policy")
        self.assertEqual(annual_leave.section_title, "Annual leave carry-forward")
        self.assertIn("31 March", annual_leave.text)

    def test_rejects_malformed_section_headings(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            policy_path = Path(temp_dir, "policy.md")
            policy_path.write_text("# Policy\n\n## Missing section ID\nText\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "Invalid section heading"):
                ingest_directory(temp_dir)

    def test_rejects_missing_policy_directory(self) -> None:
        with self.assertRaises(FileNotFoundError):
            ingest_directory("data/not-a-policy-directory")


class ChromaRetrieverTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = chromadb.EphemeralClient()

    def test_search_returns_relevant_section_and_metadata(self) -> None:
        retriever = build_index(client=self.client, collection_name="leave_test")

        results = retriever.search("How many annual leave days can carry forward?", top_k=2)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].section_id, "LV-02")
        self.assertEqual(results[0].doc_name, "Annual Leave Policy")
        self.assertEqual(results[0].section_title, "Annual leave carry-forward")
        self.assertGreater(results[0].score, results[1].score)

    def test_retrieve_uses_orchestrator_compatible_arguments(self) -> None:
        retriever = build_index(client=self.client, collection_name="orchestrator_test")

        results = retriever.retrieve("medical certificate for sick leave", k=1)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].section_id, "LV-03")

    def test_search_validates_query_and_result_count(self) -> None:
        retriever = build_index(client=self.client, collection_name="validation_test")

        for query, top_k in (("", 1), ("leave", 0), ("leave", True)):
            with self.subTest(query=query, top_k=top_k):
                with self.assertRaises(ValueError):
                    retriever.search(query, top_k)

    def test_empty_collection_returns_no_matches(self) -> None:
        collection_name = "empty_test"
        Retriever(
            [
                PolicyChunk(
                    doc_name="Policy",
                    section_id="LV-01",
                    section_title="Old policy",
                    text="Old policy text",
                )
            ],
            client=self.client,
            collection_name=collection_name,
        )
        retriever = Retriever([], client=self.client, collection_name=collection_name)

        self.assertEqual(retriever.search("annual leave"), [])


if __name__ == "__main__":
    unittest.main()
