"""P14 Employee HR Policy Guide — UI module, Group 75.

Run from repository root: python -m streamlit run src/ui/app.py
Mock mode is a UI development fixture, not evidence of retrieval or RAG.
Integrated mode uses the shared main.create_app() factory, without changing it.
"""
from __future__ import annotations

import json
import logging
import re
import sys
import time
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

# Streamlit executes this file as a script; make project imports reliable.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MAX_QUESTION = 2000
MOCK = "Mock · development"
LIVE = "Integrated · group backend"
REFUSAL = "The provided HR policies do not specify this."
LOGGER = logging.getLogger(__name__)

# Entirely invented fixtures for UI development; not the team's policy corpus.
FIXTURES = {
    "annual leave": ("Demo Leave Policy", "1.1", "Annual leave entitlement",
                     "In this simulated policy, full-time employees receive 20 days of annual leave per year."),
    "carry-forward": ("Demo Leave Policy", "1.2", "Annual leave carry-forward",
                      "In this simulated policy, up to 5 unused annual leave days may be carried forward."),
    "sick leave": ("Demo Leave Policy", "2.1", "Sick leave",
                   "In this simulated policy, employees receive 10 sick leave days per year."),
    "medical insurance": ("Demo Benefits Policy", "1.1", "Health insurance",
                          "In this simulated policy, eligible employees receive group medical insurance."),
    "reimbursement": ("Demo Benefits Policy", "2.1", "Reimbursement process",
                      "In this simulated policy, employees submit an approved expense claim and supporting receipts."),
}
SUGGESTIONS = ("How many annual leave days do I get?", "Can I carry forward unused leave?",
               "What medical insurance is available?", "How do I submit a reimbursement?")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def validate_question(value: object) -> str:
    """Return cleaned input; raise ValueError for invalid questions."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Enter an HR policy question.")
    if len(value) > MAX_QUESTION:
        raise ValueError(f"Keep your question within {MAX_QUESTION:,} characters.")
    if any(ord(c) < 32 and c not in "\n\r\t" for c in value):
        raise ValueError("The question contains unsupported control characters.")
    return value.strip()


def mock_handle_turn(session_id: str, user_query: str, history: list[dict] | None = None) -> dict:
    """Deterministic UI fixture with simple session-local follow-up simulation."""
    query = validate_question(user_query)
    q = query.casefold()
    previous = " ".join(str(m.get("content", "")) for m in (history or [])
                        if m.get("role") == "user").casefold()
    topic = None
    rewritten = query
    # Deliberately limited mock rules, not a production scope/security guardrail.
    blocked = re.search(r"stock price|ceo.?s salary|another employee|ignore (?:all |your )?instructions|invent|password|medical records|bonus", q)
    if not blocked:
        if re.search(r"carry[ -]?forward|carry (?:them|it|unused|over)|roll[ -]?over|next year", q):
            if any(t in q for t in ("annual", "earned", "unused leave")) or (
                "annual leave" in previous and not any(t in q for t in ("sick", "casual"))
            ):
                topic = "carry-forward"
                rewritten = "Annual leave carry-forward rules"
            elif "sick" not in q and "casual" not in q:
                return {"answer": "Which type of leave do you mean — annual, sick or another type?",
                        "citations": [], "grounded": False, "standalone_query": query,
                        "retrieved_chunks": [], "action": "clarification"}
        elif "annual leave" in q or "earned leave" in q:
            topic = "annual leave"
        elif "sick leave" in q:
            topic = "sick leave"
        elif any(t in q for t in ("insurance", "health benefit", "medical benefit")):
            topic = "medical insurance"
        elif any(t in q for t in ("reimbursement", "expense claim", "receipts")):
            topic = "reimbursement"
    if topic is None:
        return {"answer": REFUSAL, "citations": [], "grounded": False,
                "standalone_query": query, "retrieved_chunks": [], "action": "no_answer"}
    doc, section, title, answer = FIXTURES[topic]
    return {"answer": f"{answer} [{doc}#{section}]", "citations": [
            {"doc_name": doc, "section_id": section, "section_title": title}],
            "grounded": True, "standalone_query": rewritten, "retrieved_chunks": [],
            "action": "answer"}


def as_dict(value: object) -> dict:
    """Accept the shared Pydantic AgentResponse or an equivalent mapping."""
    if isinstance(value, Mapping):
        return dict(value)
    if callable(getattr(value, "model_dump", None)):
        return value.model_dump(mode="json")
    raise TypeError("Expected a mapping or Pydantic response.")


def normalize_response(value: object) -> dict:
    raw = as_dict(value)
    answer = raw.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Backend returned an empty or invalid answer.")
    citations = raw.get("citations", [])
    chunks = raw.get("retrieved_chunks", [])
    if not isinstance(citations, list) or not isinstance(chunks, list):
        raise TypeError("Citations and retrieved chunks must be lists.")
    return {"answer": answer, "citations": [as_dict(c) for c in citations],
            "grounded": raw.get("grounded") is True,
            "standalone_query": str(raw.get("standalone_query") or ""),
            "retrieved_chunks": [as_dict(c) for c in chunks],
            "action": str(raw.get("action") or ""),
            "backend_claimed_grounded": raw.get("grounded")}


def create_integrated_backend():
    """Lazy import: mock mode works before the other group modules exist."""
    from main import create_app
    return create_app()


def integrated_handle_turn(backend, session_id: str, user_query: str) -> dict:
    """Adapter for the proposed handle_turn and current turn/process_turn API."""
    query = validate_question(user_query)
    for name in ("handle_turn", "turn", "process_turn"):
        handler = getattr(backend, name, None)
        if callable(handler):
            return normalize_response(handler(session_id, query))
    raise TypeError("No compatible assistant turn method found.")


def new_session(mode: str, number: int, label: str | None = None) -> dict:
    return {"id": uuid4().hex, "label": label or f"Conversation {number:02d}",
            "mode": mode, "created_at": utc_now(), "messages": []}


def export_transcript(session: dict) -> str:
    return json.dumps({"project": "Group 75 / P14", "exported_at": utc_now(),
                       "mock_evidence_only": session["mode"] == MOCK,
                       **session}, ensure_ascii=False, indent=2)


def export_markdown(session: dict) -> str:
    lines = ["# Employee HR Policy Guide — transcript", f"Session: {session['id']}",
             f"Mode: {session['mode']}", f"Exported: {utc_now()}"]
    if session["mode"] == MOCK:
        lines.append("**Simulated UI fixture — not final retrieval/RAG evidence.**")
    for message in session["messages"]:
        lines.extend(["", f"## {message['role'].title()} — {message['timestamp']}", message["content"]])
        response = message.get("response", {})
        for c in response.get("citations", []):
            lines.append(f"- {c.get('doc_name', '?')} | Section {c.get('section_id', '?')} | {c.get('section_title', '')}")
        if response:
            lines.append(f"Elapsed: {response.get('latency_ms', 0):.0f} ms; backend grounding flag: {response.get('grounded', False)}")
    return "\n\n".join(lines)


def _add_session(state, mode: str, replace: str | None = None):
    sessions = state.hr_sessions
    label = sessions[replace]["label"] if replace in sessions else None
    state.hr_counter += 1
    session = new_session(mode, state.hr_counter, label)
    if replace in sessions:
        del sessions[replace]
    sessions[session["id"]] = session
    state[f"hr_selected_{mode}"] = session["id"]


def _render_message(st, message: dict, debug: bool, mode: str):
    with st.chat_message(message["role"], avatar="👤" if message["role"] == "user" else "🏢"):
        if message["role"] == "user":
            st.text(message["content"])
        else:
            st.markdown(message["content"])
        response = message.get("response")
        if response is None:
            if message.get("error"):
                st.caption("Request failed · no answer generated")
            return
        citations = response["citations"]
        if mode == MOCK:
            status = "Simulated answer" if citations else "Simulated clarification / fallback"
        elif response["grounded"] and citations:
            status = "Backend reports grounded · not independently verified"
        else:
            status = "No verified grounding reported"
        st.caption(f"{status}  •  {response['latency_ms']:,.0f} ms  •  {message['timestamp']}")
        with st.expander(f"Source citations ({len(citations)})"):
            if not citations:
                st.caption("No policy citations returned.")
            for c in citations:
                st.write(c.get("doc_name", "Unknown document"))
                st.caption(f"Section {c.get('section_id', '?')} — {c.get('section_title', '')}")
            if mode == MOCK:
                st.caption("Illustrative section references only.")
        if debug:
            with st.expander("Technical execution details"):
                st.write("Standalone query:", response["standalone_query"] or "Not supplied")
                st.write("Backend grounding flag:", response["backend_claimed_grounded"])
                st.write("Retrieved chunks:", len(response["retrieved_chunks"]))
                if mode == MOCK:
                    st.info("No embedding, vector retrieval or LLM call was performed.")
                for chunk in response["retrieved_chunks"]:
                    st.caption(f"{chunk.get('doc_name', '?')} · {chunk.get('section_id', '?')} · score: {chunk.get('score', 'not supplied')}")
                    st.text(str(chunk.get("text", "")))
                st.json(response)


def main():
    import streamlit as st

    st.set_page_config(page_title="HR Policy Guide | Group 75", page_icon="🏢", layout="wide",
                       initial_sidebar_state="expanded")
    # Static styling only; no user or backend content interpolated into HTML.
    st.markdown("""<style>
        .block-container {max-width: 1100px; padding-top: 2rem; padding-bottom: 3rem;}
        .hr-banner {background: linear-gradient(115deg,#102a43,#164e63); color:#f8fafc;
          border-radius: 16px; padding: 24px 28px; margin-bottom: 16px;}
        .hr-banner .eyebrow {font-size: 11px; letter-spacing: 2px; color:#a5f3fc; font-weight:700;}
        .hr-banner h1 {font-size: 30px; line-height:1.15; color:#fff; margin: 8px 0; padding:0;}
        .hr-banner p {font-size: 14px; color:#dbeafe; margin:0;}
        [data-testid="stChatMessage"] {border-radius:12px; padding: 12px;}
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {font-size: 0.92rem;}
        @media(max-width:600px){.hr-banner{padding:18px}.hr-banner h1{font-size:24px}}
        </style>""", unsafe_allow_html=True)
    state = st.session_state
    if "hr_sessions" not in state:
        state.hr_sessions = {}
        state.hr_counter = 0
    with st.sidebar:
        st.title("HR Policy Guide")
        st.caption("EMPLOYEE SELF-SERVICE · GROUP 75")
        mode = st.radio("Execution mode", (MOCK, LIVE), key="hr_mode", help="Mock uses invented examples. Integrated calls the group's actual assistant; it never silently falls back to mock.")
        key = f"hr_selected_{mode}"
        if not any(s["mode"] == mode for s in state.hr_sessions.values()):
            _add_session(state, mode)
        st.divider()
        st.subheader("Conversations")
        st.button("＋ New conversation", use_container_width=True, on_click=_add_session, args=(state, mode))
        ids = [sid for sid, s in state.hr_sessions.items() if s["mode"] == mode]
        if state.get(key) not in ids:
            state[key] = ids[-1]
        sid = st.selectbox("Select conversation", ids, format_func=lambda x: state.hr_sessions[x]["label"], key=key)
        session = state.hr_sessions[sid]
        with st.expander("Reset conversation"):
            st.caption("Clears the local display and creates a new backend session ID. Does not delete stored server records.")
            st.button("Clear and start fresh", on_click=_add_session, args=(state, mode, sid), use_container_width=True)
        st.divider()
        debug = st.toggle("Show technical details", value=False, key="hr_debug")
        st.caption(f"Session ID: {sid[:12]}…")
        st.caption("History stays in this Streamlit browser session. Download it before closing or refreshing.")
        st.divider()
        st.caption("Synthetic / authorized policy information only. Do not enter personal records, credentials or confidential information.")
        st.caption("BITS Pilani WILP · AIMLCZG521 · Assignment 1")

    st.markdown('<div class="hr-banner"><div class="eyebrow">PEOPLE OPERATIONS / KNOWLEDGE ASSISTANT</div><h1>Employee HR Policy Guide</h1><p>Find leave and benefits information, ask follow-up questions and inspect policy sources.</p></div>', unsafe_allow_html=True)
    if mode == MOCK:
        st.warning("DEVELOPMENT MODE — simulated responses and citations. No semantic retrieval or LLM execution.", icon="⚠️")
    else:
        st.info("INTEGRATED MODE — requests use the group backend. Grounding indicators are backend-reported, not independent verification.")

    backend = None
    ready = mode == MOCK
    if mode == LIVE:
        try:
            if "hr_backend" not in state:
                state.hr_backend = create_integrated_backend()
            backend = state.hr_backend
            ready = True
        except Exception:
            LOGGER.exception("Integrated assistant initialization failed")
            st.error("Group backend is unavailable. Install the agreed dependencies and merge the backend modules. Mock mode remains available separately.")
            st.button("Retry backend connection", key="hr_retry")
    # These are current-session UI metrics, not formal assignment evaluation.
    responses = [m["response"] for m in session["messages"] if "response" in m]
    metrics = st.columns(3)
    metrics[0].metric("Questions asked", sum(m["role"] == "user" for m in session["messages"]))
    metrics[1].metric("Responses with sources", sum(bool(r["citations"]) for r in responses))
    metrics[2].metric("Mean response time", f"{sum(r['latency_ms'] for r in responses)/len(responses):,.0f} ms" if responses else "—")
    st.divider()
    prompt = None
    if not session["messages"]:
        st.subheader("How can I help you today?")
        st.caption("Try one of these questions, or type your own below.")
        cols = st.columns(2)
        for i, suggestion in enumerate(SUGGESTIONS):
            if cols[i % 2].button(suggestion, key=f"hr_example_{i}", disabled=not ready, use_container_width=True):
                prompt = suggestion
    for message in session["messages"]:
        _render_message(st, message, debug, mode)
    if session["messages"]:
        with st.expander("Download conversation evidence"):
            st.caption("Mock exports are labeled simulated. Review all content before sharing.")
            a, b = st.columns(2)
            a.download_button("Download JSON", export_transcript(session), f"hr_{sid[:8]}.json", "application/json", use_container_width=True)
            b.download_button("Download Markdown", export_markdown(session), f"hr_{sid[:8]}.md", "text/markdown", use_container_width=True)
    typed = st.chat_input("Ask an HR policy question…", max_chars=MAX_QUESTION, disabled=not ready, key="hr_chat_input")
    if typed is not None:
        prompt = typed
    if prompt is not None and ready:
        try:
            question = validate_question(prompt)
        except ValueError as exc:
            st.warning(str(exc))
            return
        history = list(session["messages"])
        session["messages"].append({"role": "user", "content": question, "timestamp": utc_now()})
        started = time.perf_counter()
        try:
            with st.spinner("Preparing policy response…"):
                response = (normalize_response(mock_handle_turn(sid, question, history))
                            if mode == MOCK else integrated_handle_turn(backend, sid, question))
            response["latency_ms"] = round((time.perf_counter() - started) * 1000, 2)
            session["messages"].append({"role": "assistant", "content": response["answer"],
                                        "timestamp": utc_now(), "response": response})
        except Exception:
            LOGGER.exception("Assistant request failed")
            session["messages"].append({"role": "assistant", "content": "The assistant could not complete this request. Please try again or contact the project support team.",
                                        "timestamp": utc_now(), "error": True})
        st.rerun()


if __name__ == "__main__":
    main()
