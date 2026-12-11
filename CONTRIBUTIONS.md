# CONTRIBUTIONS.md

## Employee HR Policy Guide — P14

**Course:** Conversational AI (`S1-26_AIMLCZG521`)  
**Assignment:** Assignment 1 — Phase I  
**Group:** 75  
**Repository:** https://github.com/Codfish71/AIMLCZG521-Group75-P14-Conversational-AI

This file records implementation ownership from the team's Phase I technical report and the public repository README. 


## 1. Team ownership

| Member | BITS ID | Primary ownership |
|---|---|---|
| Pendal Prathamesh KrishnaKumar Hemlata | `2025AA05633` | Contracts, prompts, orchestration, Gemini integration, entry point |
| Iyer R Shobhana Raghuraman Jaya | `2025AA05258` | Synthetic HR corpus, ingestion, ChromaDB semantic retrieval, persistent indexing, retrieval tests |
| Saiprasad Mundhe | `2025AA05301` | SQLite session memory, follow-up rewriting, citation formatting/validation, rewriting evaluation |
| Gyanendra Prasad | `2025AA05771` | Streamlit UI, mock backend, fixtures, scenario tests, evaluation harness |

## 2. Individual contributions

### 2.1 Pendal Prathamesh KrishnaKumar Hemlata

**Owned files and responsibilities**
- `src/models/contracts.py` — shared Pydantic contracts.
- `src/core/prompts.py` — grounding prompts and response constraints.
- `src/core/orchestrator.py` — turn orchestration and refusal workflow.
- `src/core/llm.py` — Gemini client integration.
- `main.py` — application factory / entry point.
- Synonym support and the UI selector correction recorded in the report.

**Commit IDs recorded in the report:**  
`d115ecb`, `1c7a301`, `8a6a38c`, `9996cc9`, `ac5dbb2`, `bac08d4`, `0892d06`, `a29ac4b`, `f49b90c`

**Technical challenge and resolution:** The report records eight Streamlit AppTest failures caused by a label-mapped selector. The selector was corrected to use labels as keys, restoring the reported 173/173 passing tests at revision `f49b90c`.

**Evidence:** `tests/test_orchestrator.py`, `tests/test_llm.py`, the source files above and the associated Git history.

**Video segment recorded in the report:** `00:00–02:08` — architecture walkthrough, orchestrator refusal paths and Gemini mode. A later live-demo and Git commit segment is recorded at `16:47–19:49`.

**Cross-module review:** The report records PR #5 (orchestrator integration) as merged by Saiprasad.  
**Member's own review statement to complete:** `[Name the non-owned module personally reviewed, checks performed and PR/commit link. Do not infer review ownership from a merge.]`

### 2.2 Iyer R Shobhana Raghuraman Jaya

**Owned files and responsibilities**
- `data/hr_policies/` — 12 synthetic Markdown policy files containing 48 sections.
- `src/retrieval/ingest.py` — policy parsing and section-level chunk creation.
- `src/retrieval/retriever.py` — ChromaDB semantic retrieval and persistent index management.
- SHA-256 corpus fingerprinting to detect content changes and rebuild a stale index.
- `tests/test_retrieval.py` — retrieval, persistence and Windows-compatibility tests.

**Commit IDs recorded in the report:**  
`f97a85e`, `3d192e4`, `70a6f10`, `1125bc4`

**Technical challenge and resolution:** Corpus edits could leave a stale persistent vector index. SHA-256 corpus fingerprinting and automatic index rebuilding were added to ensure the index reflects the current policy content. The report also records filename-based citation improvements and Windows-compatible test cleanup.

**Evidence:** `data/hr_policies/`, `src/retrieval/ingest.py`, `src/retrieval/retriever.py`, `tests/test_retrieval.py`, `evidence/hr_policy_corpus_handover.md`, retrieval outputs/relevance scores and index persistence/rebuild evidence.

**Video segment recorded in the report:** `02:09–05:34` — HR policy corpus structure, section-level ingestion, index rebuild on corpus changes, semantic retrieval and relevance scores.

**Cross-module review:** The report records PR #1 (retrieval) as merged by Gyanendra; PR #2 (memory and rewriter) and PR #3 (retrieval citation fix) as merged by Shobhana. These are merge-history facts, not by themselves proof of a substantive review.  
**Member's own review statement to complete:** `[Name the non-owned module personally reviewed, checks performed and PR/commit link.]`

### 2.3 Saiprasad Mundhe

**Owned files and responsibilities**
- `src/memory/session_store.py` — SQLite-backed session history.
- `src/rag/query_rewriter.py` — follow-up rewriting and topic resolution.
- `src/rag/citation_formatter.py` — context formatting and citation validation.
- `evidence/rewrite_eval.py` — rewriting ablation/evaluation.

**Commit IDs recorded in the report:**  
`0814bf2`, `ab5f3a7`, `d58b5d4`

**Technical challenge and resolution:** Follow-up questions without an explicit topic could retrieve incorrect policy sections. Rule-based rewriting using recent session history improved Hit@4 from `0.692` to `1.000` over the 13 reported evaluation cases.

**Evidence:** `src/memory/session_store.py`, `src/rag/query_rewriter.py`, `src/rag/citation_formatter.py`, `evidence/rewrite_eval.py`, `tests/test_memory_rag.py`.

**Video segment recorded in the report:** `05:35–12:44` — live follow-up rewriting, session isolation and rewriting ablation.

**Cross-module review:** The report records PR #5 (orchestrator integration) as merged by Saiprasad.  
**Member's own review statement to complete:** `[Name the non-owned module personally reviewed, checks performed and PR/commit link. A merge alone is not a review record.]`

### 2.4 Gyanendra Prasad

**Owned files and responsibilities**
- `src/ui/app.py` — Streamlit UI.
- `src/ui/mock_backend.py` — mock backend / fixture replay.
- `evidence/run_eval.py` — backend evaluation harness.
- UI, end-to-end scenario and negative-case tests.

**Commit IDs recorded in the report:**  
`3b34804`, `f556de7`, `5d3ccea`, `90f2124`, `6193b01`

**Technical challenge and resolution:** The implementation keeps mock/fixture replay separate from integrated backend execution and validates backend responses. Response normalization rejects citations not supported by returned evidence.

**Evidence:** `src/ui/app.py`, `src/ui/mock_backend.py`, `evidence/run_eval.py`, `tests/test_ui.py`, `tests/test_e2e_scenarios.py`, `tests/test_negative_cases.py`.

**Video segment recorded in the report:** `12:45–16:46` — UI end-to-end flow, transcript export, evaluation harness and pytest run.

**Cross-module review:** The report records PR #1 (retrieval) as merged by Gyanendra.  
**Member's own review statement to complete:** `[Name the non-owned module personally reviewed, checks performed and PR/commit link.]`

## 3. Pull-request and integration trail

The technical report records the following:

| Pull request | Reported scope | Reported merge actor |
|---|---|---|
| PR #1 | Retrieval | Gyanendra |
| PR #2 | Memory and query rewriter | Shobhana |
| PR #3 | Retrieval citation fix | Shobhana |
| PR #5 | Orchestrator integration | Saiprasad |
| PRs #4, #6, #7 and #9 | Reported as merged by their authors | Verify scope and review details in GitHub |


## 4. Shared application flow

The independently owned modules are integrated into one conversational workflow:

1. The UI validates and submits a query with a session ID.
2. The orchestrator loads recent conversation history.
3. The query rewriter resolves context-dependent follow-up questions.
4. The retriever searches indexed synthetic HR policy sections.
5. The generator returns a grounded answer, or the extractive fallback returns a retrieved passage.
6. Citation validation checks citations against retrieved evidence.
7. The session store persists user and assistant turns.
8. The UI displays the answer and its sources.

The project report records 173 automated tests passing at the stated revision. Re-run the repository test suite to verify the current checkout; this result does not imply that every possible query is answered correctly.

## 5. Demonstration details

| Member | Segment in video | Shows |
|---|---|---|
| Prathamesh Pendal | `00:00–02:08` | Architecture walkthrough, orchestrator refusal paths, Gemini mode |
| Iyer R Shobhana Raghuraman Jaya | `02:09–05:34` | HR policy corpus structure, section-level ingestion, index rebuild on corpus changes, semantic retrieval and relevance scores |
| Saiprasad Mundhe | `05:35–12:44` | Follow-up rewriting live, session isolation, rewriting ablation |
| Gyanendra Prasad | `12:45–16:46` | UI end to end, transcript export, evaluation harness and pytest run |
| Prathamesh Pendal | `16:47–19:49` | Live demo, Git commits |


## Repository

https://github.com/Codfish71/AIMLCZG521-Group75-P14-Conversational-AI

---