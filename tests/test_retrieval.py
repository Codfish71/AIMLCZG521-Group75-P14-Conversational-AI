"""Focused tests for policy ingestion and ChromaDB retrieval."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import chromadb

from src.models.contracts import PolicyChunk
from src.rag.query_rewriter import QueryRewriter
from src.retrieval.ingest import ingest_directory
from src.retrieval.retriever import Retriever, build_index


class PolicyIngestionTests(unittest.TestCase):
    def test_ingests_all_policy_sections_with_document_metadata(self) -> None:
        chunks = ingest_directory("data/hr_policies")

        self.assertEqual(len(chunks), 48)
        annual_leave = next(chunk for chunk in chunks if chunk.section_id == "LV-02")
        self.assertEqual(annual_leave.doc_name, "annual_leave_policy.md")
        self.assertEqual(annual_leave.section_title, "Annual leave carry-forward")
        self.assertIn("31 March", annual_leave.text)
        annual_entitlement = next(chunk for chunk in chunks if chunk.section_id == "LV-01")
        self.assertIn("casual leave (cl)", annual_entitlement.text.lower())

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
        self.assertEqual(results[0].doc_name, "annual_leave_policy.md")
        self.assertEqual(results[0].section_title, "Annual leave carry-forward")
        self.assertGreater(results[0].score, results[1].score)

    def test_casual_leave_queries_retrieve_annual_leave_entitlement(self) -> None:
        retriever = build_index(client=self.client, collection_name="casual_leave_test")

        for question in ("casual leave", "How many casual leaves can I take at once?"):
            with self.subTest(question=question):
                query = QueryRewriter().rewrite(question, [])
                results = retriever.search(query, top_k=4)

                annual_leave = next(
                    (chunk for chunk in results if chunk.section_id == "LV-01"), None
                )
                self.assertIsNotNone(annual_leave)
                self.assertIn("casual leave", annual_leave.text.lower())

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

    def test_persistent_index_is_reused_when_corpus_is_unchanged(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            client = chromadb.PersistentClient(path=temp_dir)
            chunks = ingest_directory("data/hr_policies")
            first = Retriever(chunks, client=client, collection_name="persistent_test")

            with patch.object(
                first._collection,
                "upsert",
                wraps=first._collection.upsert,
            ) as upsert:
                second = Retriever(chunks, client=client, collection_name="persistent_test")

            self.assertEqual(second._collection.count(), 48)
            self.assertEqual(
                second._collection.metadata["corpus_sha256"],
                first._collection.metadata["corpus_sha256"],
            )
            self.assertEqual(
                second.search("annual leave carry-forward", top_k=1)[0].section_id,
                "LV-02",
            )
            upsert.assert_not_called()

    def test_persistent_index_rebuilds_when_corpus_changes(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            client = chromadb.PersistentClient(path=temp_dir)
            first_chunk = PolicyChunk(
                doc_name="Policy",
                section_id="LV-01",
                section_title="Old policy",
                text="Old policy text",
            )
            updated_chunk = first_chunk.model_copy(
                update={"section_title": "Updated policy", "text": "Updated policy text"}
            )
            Retriever([first_chunk], client=client, collection_name="changed_test")

            retriever = Retriever([updated_chunk], client=client, collection_name="changed_test")

            self.assertEqual(retriever._collection.count(), 1)
            self.assertEqual(
                retriever.search("updated policy", top_k=1)[0].text,
                "Updated policy text",
            )


if __name__ == "__main__":
    unittest.main()
