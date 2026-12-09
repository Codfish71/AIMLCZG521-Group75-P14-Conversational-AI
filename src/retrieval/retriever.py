"""ChromaDB-backed semantic search over HR policy chunks."""

from collections.abc import Iterable
import hashlib
import json
from pathlib import Path

import chromadb
from chromadb.api import ClientAPI

from src.models.contracts import PolicyChunk
from src.retrieval.ingest import ingest_directory


def _corpus_fingerprint(chunks: list[PolicyChunk]) -> str:
    corpus = [
        {
            "doc_name": chunk.doc_name,
            "section_id": chunk.section_id,
            "section_title": chunk.section_title,
            "text": chunk.text,
        }
        for chunk in chunks
    ]
    serialized = json.dumps(corpus, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


class Retriever:
    """Index policy chunks in ChromaDB and return their best semantic matches."""

    def __init__(
        self,
        chunks: Iterable[PolicyChunk],
        *,
        client: ClientAPI | None = None,
        persist_directory: str | Path = "data/chroma_db",
        collection_name: str = "hr_policies",
    ) -> None:
        self._client = (
            client
            if client is not None
            else chromadb.PersistentClient(path=str(persist_directory))
        )
        policy_chunks = list(chunks)
        fingerprint = _corpus_fingerprint(policy_chunks)
        metadata = {"hnsw:space": "cosine", "corpus_sha256": fingerprint}
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata=metadata,
        )
        collection_metadata = self._collection.metadata or {}
        if (
            collection_metadata.get("corpus_sha256") == fingerprint
            and self._collection.count() == len(policy_chunks)
        ):
            return

        self._client.delete_collection(name=collection_name)
        self._collection = self._client.create_collection(
            name=collection_name,
            metadata=metadata,
        )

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
    persist_directory: str | Path = "data/chroma_db",
    collection_name: str = "hr_policies",
) -> Retriever:
    """Ingest the policy corpus and build a ChromaDB-backed retriever."""
    return Retriever(
        ingest_directory(policy_directory),
        client=client,
        persist_directory=persist_directory,
        collection_name=collection_name,
    )
