# Group 75 / P14 — test fixtures v2.0

Based on the exact 12 Markdown files in `Group75_Shobhana_HR_Policies_v1.zip` (48 sections). These are test inputs, expected outputs and mock fixtures, not runtime evidence. No actual test executions are claimed.

## Files and use

- `corpus_manifest.json`: canonical H1 titles, section IDs, source hashes. Only index `data/hr_policies/*.md`; never index fixtures.
- `mock_policy_chunks.json`: exact source text, simulated score 0.95; not measured similarity.
- `mock_responses.json`: deterministic sample AgentResponse dictionaries for functional and selected negative tests; validate using `AgentResponse.model_validate(response)`.
- `positive_cases.json`: 48 section-level plus 4 cross-section cases.
- `negative_cases.json`: 18 cases; distinguishes no evidence, policy limitations with citations, input validation, clarification and safe controls.
- `mock_conversations.json`: 8 multi-turn cases; expected rewrite meaning rather than exact text.
- `session_cases.json`: 3 isolation/reset tests.
- `mock_errors.json`: 6 injected backend/error cases. Inject failures in test harness; do not send exception names as queries.
- `ui_cases.json`: 8 UI behavior cases.
- `evaluation_dataset.json`: all 95 case definitions; duplicated for convenience, not additional cases.
- `evaluation_results_template.json`: all actual results null and status NOT_RUN.
- Markdown companions: manual review and recording.

## Integration and assertion rules

The repository contract uses `answer`, `citations`, `grounded`, `standalone_query`, `retrieved_chunks`. Citation fields are `doc_name`, `section_id`, `section_title`; chunks additionally have `text`, `score`. Canonical `doc_name` is the document H1. If the final ingester uses filenames instead, normalize via the manifest before comparing; confirm with Shobhana. Use section IDs plus document identity, not substring matches. Assert required citations are present; allow other relevant valid citations; reject nonexistent IDs and unsupported claims. Do not demand exact wording of answers or rewritten queries. Gold answers are semantic references; inspect for contradictions and omitted qualifications. Mock scores are not thresholds for production retrieval. No-evidence tests target grounded false and no citations; a policy explicitly stating a limit is absent can be grounded true with the relevant citation. Safe controls and clarification may allow multiple valid behaviors; assess manually. For UI validation, verify no backend call. For sessions, use actual independent session IDs and ordered steps. For mock conversation fixtures, select response by scenario and turn (not global query alone). Reset must clear UI state and prevent old history leaking into new session.

## Assignment evidence

Use P001, P005, P025, P033, M001 as five distinct minimum functional scenarios (plus N001 and N005 as negative tests); run additional cases as feasible. Record actual results, pass/fail, screenshots/logs, commit and backend mode. Multi-turn evidence must demonstrate actual history and retrieval. Mock runs establish UI/test-harness behavior only; do not treat them as final semantic retrieval/RAG evidence. Phase I only. AI-assisted fixtures: review, adapt, validate and disclose actual contributions.

## Installation

Extract ZIP at repository root. This package intentionally does not overwrite source code or policy files. Existing `tests/fixtures/ui_mock/` from v1 is superseded for final evaluation; archive or remove obsolete fixtures after review, and do not index them. Current `app.py` and test scripts must be wired to these fixtures; this package does not implement a backend or execute tests. Final policy corpus and ingestion must match the manifest.
