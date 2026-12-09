# Follow-up Query Rewriting: Retrieval Evaluation

Run: 2026-12-09 17:43 | Cases: 13 | k = 4

## Summary

| Metric | Baseline (raw follow-up) | With rewriting | Change |
|---|---|---|---|
| hit@4 | 0.692 | 1.000 | +0.308 |
| hit@1 | 0.231 | 0.538 | +0.307 |
| mrr | 0.378 | 0.712 | +0.334 |

## Per-case results

| # | Follow-up | Rewritten query | Expected | Baseline rank | Rewritten rank |
|---|---|---|---|---|---|
| 1 | What about carry-forward? | annual leave carry-forward | LV-02 | 4 | 1 |
| 2 | Can those be carried forward? | Can those be carried forward (sick leave) | LV-07 | 3 | 1 |
| 3 | Who do I need to notify? | Who do I need to notify? | SL-01 | 2 | 2 |
| 4 | How do I request it? | How do I request it (parental leave) | PL-02 | miss | 1 |
| 5 | What about approval? | special leave approval | SP-03 | miss | 1 |
| 6 | What if I have to work on one? | public holidays I have to work on one | HP-02 | 4 | 2 |
| 7 | Can I cancel it later? | Can I cancel it later (leave application) | LA-02 | 1 | 1 |
| 8 | Which expenses are eligible? | Which expenses are eligible (travel expense) | TE-02 | 1 | 1 |
| 9 | How do I make a claim? | How do I make a claim? | HI-03 | 3 | 3 |
| 10 | Do I get time off for it? | Do I get time off for it (learning and development) | LD-03 | 4 | 3 |
| 11 | What documents do I need? | What documents do I need (wellness benefit) | EB-01 | miss | 1 |
| 12 | What about security rules? | remote work security rules | WA-04 | 1 | 4 |
| 13 | Are they flexible? | Are they flexible (working hours) | WH-01 | miss | 3 |
