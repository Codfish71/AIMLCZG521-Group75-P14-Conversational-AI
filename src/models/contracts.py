"""Frozen shared Pydantic contracts for the HR policy assistant."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PolicyChunk(BaseModel):
    model_config = ConfigDict(frozen=True)

    doc_name: str
    section_id: str
    section_title: str
    text: str
    score: float = 0.0


class Citation(BaseModel):
    model_config = ConfigDict(frozen=True)

    doc_name: str
    section_id: str
    section_title: str


class SessionTurn(BaseModel):
    model_config = ConfigDict(frozen=True)

    role: Literal["user", "assistant"]
    content: str


class AgentResponse(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    grounded: bool = False
    standalone_query: str = ""
    retrieved_chunks: list[PolicyChunk] = Field(default_factory=list)
