# Employee HR Policy Guide (P14) — Conversational AI (AIMLCZG521)

**Course:** Conversational AI (`S1-26_AIMLCZG521`) — Assignment 1 (Phase I)  
**Group ID:** Group 75  
**Allotted Project:** **P14 — Employee HR Policy Guide**  
**Project Calculation:** `((5258 + 5771 + 5301 + 5633) mod 50) + 1 = (21963 mod 50) + 1 = 13 + 1 = 14`

---

## 1. Project Purpose & Scope

The **Employee HR Policy Guide** is a stateful, citation-grounded conversational assistant that helps employees query company leave, benefits, and work-arrangement policies.

### Syllabus Alignment (L1–L8 Only)
* **L1–L3 (Core Dialogue & Output Control):** Multi-turn dialogue management, intent/scope gating, structured prompt constraints, and safe refusal fallbacks when policies are absent.
* **L6 (Semantic Retrieval):** Chunking synthetic HR policy Markdown documents with explicit section metadata (`doc_name`, `section_id`, `section_title`) and retrieving top-$k$ passages via vector embeddings.
* **L7–L8 (Grounded RAG & Multi-Turn Context):** Resolving follow-up questions using conversation history (e.g., *"What about carry-forward for that?"*) and generating answers strictly grounded in retrieved policy excerpts with verifiable section citations.

> **Strict Phase I Exclusion:** Phase II features (role-aware permissions, policy-change tracking, L9–L16 governance/multi-agent pipelines) are **out of scope** and must not be implemented in Phase I.

---

## 2. System Architecture & Data Flow

```text
[User Query + Session ID]
          │
          ▼
┌───────────────────────────────┐
│  1. Application Caller        │
└───────────────┬───────────────┘
                │
                ▼
┌───────────────────────────────┐     ┌──────────────────────────────────┐
│  2. Core Orchestrator         │────►│  3. Memory & RAG Helpers         │
│     (src/core)                │◄────│     (src/memory & src/rag)       │
└───────────────┬───────────────┘     │  • Load/save session turns       │
                │                     │  • Rewrite follow-up query       │
                │ Standalone Query    └──────────────────────────────────┘
                ▼
┌───────────────────────────────┐
│  4. Semantic Retriever        │  ◄── Vector search over synthetic HR
│     (src/retrieval)           │      policies (returns PolicyChunk[])
└───────────────┬───────────────┘
                │ Retrieved Chunks + Metadata
                ▼
┌───────────────────────────────┐
│  5. Grounded LLM Generation   │  ◄── Strict citation-only prompt +
│     & Output Validation       │      ungrounded refusal guardrail
└───────────────┬───────────────┘
                │
                ▼
[AgentResponse: Answer + Section Citations + Grounding Flag]
```

## Core turn API

`PolicyAssistant.handle_turn(session_id, user_query)` reads conversation history,
rewrites follow-up questions, retrieves policy chunks, and returns an
`AgentResponse`. Its injected `retriever_fn` accepts a standalone query;
`memory_store` provides `get_history()` and `append_turn()`. An optional
`llm_generate(prompt)` receives the strict grounding prompt and formatted
retrieved context. When no generator is configured, the assistant returns the
top retrieved passage with its section citation.

With Gemini configured, natural-language questions are normalized to one of the
indexed policy topics before retrieval; out-of-scope questions are refused.
Without Gemini, built-in topic aliases (for example, casual leave, PTO, or
vacation days for annual leave) are normalized before retrieval, and follow-up
rewriting uses conversation history. Questions with no usable retrieved context
or uncited/invalid model citations also receive the standard refusal.

## Retrieval development

The policy retriever stores its ChromaDB index under `data/chroma_db/`. It reuses
the index when the policy corpus is unchanged and rebuilds it when the content changes.
The default embedding model is downloaded and cached on the first index build.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

The backend factory is available as `main.create_app()`; UI implementation is
outside this backend package.

Set `GEMINI_API_KEY` in `.env` to a Google AI Studio API key. The optional
`GEMINI_MODEL` setting defaults to `gemini-2.5-flash`. Keep `.env` private; it is
git-ignored. Without a configured key the assistant returns cited retrieved
policy passages without calling Gemini.
Google currently deprecates `gemini-2.5-flash` and routes requests to
`gemini-3.5-flash-lite`; set `GEMINI_MODEL` to another supported model if desired.
See the [Gemini 2.5 Flash model notes](https://aistudio.google.com/docs/models/gemini-2.5-flash).

Run the unit tests from the repository root with:

```bash
python -m pytest -q
```

`ingest_directory("data/hr_policies")` parses one `PolicyChunk` per `## SECTION-ID — Title`
heading. `build_index()` creates or reuses the ChromaDB index, and `search(query, top_k)`
returns ranked chunks with document and section metadata.
