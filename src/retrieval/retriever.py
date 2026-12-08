"""ChromaDB-backed semantic search over HR policy chunks."""

from collections.abc import Iterable
from pathlib import Path

import chromadb

from chromadb.api import ClientAPI

from src.models.contracts import PolicyChunk
from src.retrieval.ingest import ingest_directory


class Retriever:
    """Index policy chunks in ChromaDB and return their best semantic matches."""

    def __init__(
        self,
        chunks: Iterable[PolicyChunk],
        *,
        client: ClientAPI | None = None,
        collection_name: str = "hr_policies",
    ) -> None:
        self._client = client if client is not None else chromadb.Client()
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        existing_ids = self._collection.get(include=[])["ids"]
        if existing_ids:
            self._collection.delete(ids=existing_ids)

        policy_chunks = list(chunks)
        if not policy_chunks:
            return

        ids = [f"{chunk.doc_name}::{chunk.section_id}" for chunk in policy_chunks]
        self._collection.upsert(
            ids=ids,
            documents=[chunk.text for chunk in policy_chunks],
            metadatas=[
                {
                    "doc_name": chunk.doc_name,
                    "section_id": chunk.section_id,
                    "section_title": chunk.section_title,
                }
                for chunk in policy_chunks
            ],
        )

    def search(self, query: str, top_k: int = 4) -> list[PolicyChunk]:
        """Return up to ``top_k`` policy sections ranked by cosine similarity."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        if type(top_k) is not int or top_k < 1:
            raise ValueError("top_k must be a positive integer")

        count = self._collection.count()
        if count == 0:
            return []

        results = self._collection.query(
            query_texts=[query],
            n_results=min(top_k, count),
            include=["documents", "metadatas", "distances"],
        )
        documents = results["documents"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]

        return [
            PolicyChunk(
                doc_name=metadata["doc_name"],
                section_id=metadata["section_id"],
                section_title=metadata["section_title"],
                text=document,
                score=1.0 - distance,
            )
            for document, metadata, distance in zip(documents, metadatas, distances)
        ]

    def retrieve(self, query: str, k: int = 4) -> list[PolicyChunk]:
        """Compatibility adapter for the orchestrator's ``retrieve(query, k)`` API."""
        return self.search(query, top_k=k)


def build_index(
    policy_directory: str | Path = "data/hr_policies",
    *,
    client: ClientAPI | None = None,
    collection_name: str = "hr_policies",
) -> Retriever:
    """Ingest the policy corpus and build a ChromaDB-backed retriever."""
    return Retriever(
        ingest_directory(policy_directory),
        client=client,
        collection_name=collection_name,
    )
