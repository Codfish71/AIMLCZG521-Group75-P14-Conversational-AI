"""Experiment: does follow-up query rewriting improve retrieval?
Owner: Saiprasad Mundhe (2025AA05301). Experimental artifact for L7-L8.

For each two-turn conversation, the follow-up question is sent to the real
ChromaDB retriever twice:
  A) baseline  - the follow-up exactly as the user typed it
  B) rewritten - the follow-up after QueryRewriter.rewrite(query, history)
A case is a hit if the expected section ID is in the top-k results.

Run from repo root:
    python -m evidence.rewrite_eval            (default k=4)
    python -m evidence.rewrite_eval --k 1
Outputs: evidence/rewrite_eval_results.md and evidence/rewrite_eval_results.json

The eval uses an in-memory Chroma client, so it does not modify data/chroma_db.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from src.models.contracts import SessionTurn
from src.rag.query_rewriter import QueryRewriter

OUT_DIR = Path(__file__).resolve().parent

# (policy file, first question, follow-up, expected section ID)
# Expected IDs come from docs/hr_policy_corpus_handover.md section titles.
# Follow-ups deliberately avoid naming the topic, as real users do.
CASES = [
    ("annual_leave_policy", "How many annual leave days do I get?", "What about carry-forward?", "LV-02"),
    ("sick_leave_policy", "How many sick leave days do I get each year?", "Can those be carried forward?", "LV-07"),
    ("sick_leave_policy", "What is the sick leave policy?", "Who do I need to notify?", "SL-01"),
    ("parental_leave_policy", "How long is parental leave?", "How do I request it?", "PL-02"),
    ("special_leave_policy", "Do we get bereavement leave?", "What about approval?", "SP-03"),
    ("holiday_policy", "Which public holidays do we get?", "What if I have to work on one?", "HP-02"),
    ("leave_application_policy", "How do I apply for leave?", "Can I cancel it later?", "LA-02"),
    ("travel_expense_policy", "Do I need approval for business travel?", "Which expenses are eligible?", "TE-02"),
    ("health_insurance_policy", "What does health insurance cover?", "How do I make a claim?", "HI-03"),
    ("learning_development_policy", "Is there a learning allowance?", "Do I get time off for it?", "LD-03"),
    ("employee_benefits_policy", "Is there a wellness benefit?", "What documents do I need?", "EB-01"),
    ("remote_work_policy", "Can I work from home?", "What about security rules?", "WA-04"),
    ("working_hours_policy", "What are the working hours?", "Are they flexible?", "WH-01"),
]


def rank_of(expected: str, chunks) -> int | None:
    for i, c in enumerate(chunks, start=1):
        if c.section_id == expected:
            return i
    return None


def evaluate(retriever, rewriter: QueryRewriter, k: int = 4) -> dict:
    rows = []
    for policy, first_q, follow_up, expected in CASES:
        history = [SessionTurn(role="user", content=first_q),
                   SessionTurn(role="assistant", content="(previous answer)")]
        rewritten = rewriter.rewrite(follow_up, history)
        base_chunks = retriever.retrieve(follow_up, k=k)
        rw_chunks = retriever.retrieve(rewritten, k=k)
        rows.append({
            "policy": policy, "first_question": first_q, "follow_up": follow_up,
            "rewritten_query": rewritten, "expected_section": expected,
            "baseline_top": [c.section_id for c in base_chunks],
            "rewritten_top": [c.section_id for c in rw_chunks],
            "baseline_rank": rank_of(expected, base_chunks),
            "rewritten_rank": rank_of(expected, rw_chunks),
        })

    def summary(key):
        ranks = [r[key] for r in rows]
        n = len(ranks)
        return {
            f"hit@{k}": round(sum(r is not None for r in ranks) / n, 3),
            "hit@1": round(sum(r == 1 for r in ranks) / n, 3),
            "mrr": round(sum(1 / r for r in ranks if r) / n, 3),
        }

    return {"k": k, "cases": len(rows),
            "baseline": summary("baseline_rank"),
            "rewritten": summary("rewritten_rank"),
            "rows": rows}


def to_markdown(result: dict) -> str:
    k = result["k"]
    b, r = result["baseline"], result["rewritten"]
    lines = [
        "# Follow-up Query Rewriting: Retrieval Evaluation",
        "",
        f"Run: {datetime.now():%Y-%m-%d %H:%M} | Cases: {result['cases']} | k = {k}",
        "",
        "## Summary",
        "",
        "| Metric | Baseline (raw follow-up) | With rewriting | Change |",
        "|---|---|---|---|",
    ]
    for m in (f"hit@{k}", "hit@1", "mrr"):
        lines.append(f"| {m} | {b[m]:.3f} | {r[m]:.3f} | {r[m]-b[m]:+.3f} |")
    lines += [
        "",
        "## Per-case results",
        "",
        "| # | Follow-up | Rewritten query | Expected | Baseline rank | Rewritten rank |",
        "|---|---|---|---|---|---|",
    ]
    for i, row in enumerate(result["rows"], 1):
        fmt = lambda x: str(x) if x else "miss"
        lines.append(f"| {i} | {row['follow_up']} | {row['rewritten_query']} | "
                     f"{row['expected_section']} | {fmt(row['baseline_rank'])} | "
                     f"{fmt(row['rewritten_rank'])} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--k", type=int, default=4)
    args = parser.parse_args()

    import chromadb
    from src.retrieval.retriever import build_index

    retriever = build_index("data/hr_policies", client=chromadb.EphemeralClient(),
                            collection_name="rewrite_eval")
    result = evaluate(retriever, QueryRewriter(), k=args.k)

    (OUT_DIR / "rewrite_eval_results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    md = to_markdown(result)
    (OUT_DIR / "rewrite_eval_results.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
