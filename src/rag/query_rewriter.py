"""Follow-up query rewriter (Owner: Saiprasad Mundhe).

Turns a context-dependent follow-up ("What about carry-forward?") into a
standalone retrieval query ("annual leave carry-forward") using session history.

Default mode is rule-based: deterministic, offline, no API key needed.
An optional llm_fn can be passed; if it fails or returns nothing, the rule-based
result is used instead.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Sequence

from src.models.contracts import SessionTurn

# Canonical topic -> surface forms users may type. Keep aligned with the
# section titles in data/hr_policies/ (Shobhana's corpus).
TOPIC_SYNONYMS: dict[str, list[str]] = {
    "annual leave": ["annual leave", "annual leaves", "earned leave", "privilege leave", "vacation"],
    "sick leave": ["sick leave", "sick leaves", "medical leave"],
    "parental leave": ["parental leave", "maternity leave", "paternity leave"],
    "health insurance": ["health insurance", "medical insurance", "mediclaim"],
    "wellness allowance": ["wellness allowance", "fitness allowance", "gym"],
    "relocation reimbursement": ["relocation"],
    "internet reimbursement": ["internet reimbursement", "internet allowance", "broadband"],
    "remote work": ["remote work", "work from home", "wfh", "hybrid work", "hybrid"],
    "core hours": ["core hours", "working hours"],
    "public holidays": ["public holiday", "public holidays", "holiday list"],
}

FOLLOW_UP_PREFIXES = re.compile(
    r"^\s*(what about|how about|and what about|and|also|what if|then)\b[\s,]*",
    re.IGNORECASE,
)
REFERENCE_WORDS = re.compile(
    r"\b(it|its|that|this|those|these|them|they|same|the above)\b", re.IGNORECASE
)
MAX_WORDS_FOR_SHORT_FOLLOW_UP = 5

LLM_PROMPT = (
    "Rewrite the user's last question as a standalone HR policy search query.\n"
    "Use the conversation only to resolve references like 'that' or 'it'.\n"
    "Return only the rewritten query.\n\nConversation:\n{history}\n\n"
    "Last question: {query}\nStandalone query:"
)


def find_topic(text: str) -> str | None:
    lowered = text.lower()
    for topic, forms in TOPIC_SYNONYMS.items():
        if any(re.search(rf"\b{re.escape(f)}\b", lowered) for f in forms):
            return topic
    return None


def is_follow_up(query: str) -> bool:
    if FOLLOW_UP_PREFIXES.match(query) or REFERENCE_WORDS.search(query):
        return True
    return len(query.split()) <= MAX_WORDS_FOR_SHORT_FOLLOW_UP


class QueryRewriter:
    def __init__(self, llm_fn: Callable[[str], str] | None = None):
        self.llm_fn = llm_fn

    def rewrite(self, message: str, history: Sequence[SessionTurn]) -> str:
        """Method called by the orchestrator."""
        query = (message or "").strip()
        if not query or not history:
            return query
        if self.llm_fn:
            rewritten = self._rewrite_with_llm(query, history)
            if rewritten:
                return rewritten
        return self._rewrite_with_rules(query, history)

    def _rewrite_with_rules(self, query: str, history: Sequence[SessionTurn]) -> str:
        # Already self-contained: it names its own topic.
        if find_topic(query) or not is_follow_up(query):
            return query
        topic = self._topic_from_history(history)
        if topic is None:
            return query
        stripped = FOLLOW_UP_PREFIXES.sub("", query).strip().rstrip("?").strip()
        if stripped and stripped != query.rstrip("?").strip():
            # "What about carry-forward?" -> "annual leave carry-forward"
            return f"{topic} {stripped}"
        # "How many of those can I carry forward?" -> "... (annual leave)"
        return f"{query.rstrip('?').strip()} ({topic})"

    @staticmethod
    def _topic_from_history(history: Sequence[SessionTurn]) -> str | None:
        # Most recent user turn first, then assistant turns as a fallback.
        for role in ("user", "assistant"):
            for turn in reversed(history):
                if turn.role == role:
                    topic = find_topic(turn.content)
                    if topic:
                        return topic
        return None

    def _rewrite_with_llm(self, query: str, history: Sequence[SessionTurn]) -> str | None:
        convo = "\n".join(f"{t.role}: {t.content}" for t in history)
        try:
            out = self.llm_fn(LLM_PROMPT.format(history=convo, query=query))
        except Exception:
            return None
        out = (out or "").strip().strip('"').strip()
        return out or None


def rewrite_query(query: str, history: Sequence[SessionTurn]) -> str:
    """Function form kept for the original task description."""
    return QueryRewriter().rewrite(query, history)
