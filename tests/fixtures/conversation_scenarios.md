# Multi-turn and session scenarios

Expected results only. Each scenario starts with a clean session unless specified.

## M001 — Annual leave follow-up
- Turn 1: How many annual leave days do I get?
  - Rewrite meaning: How many annual leave days do employees get?
  - Expected: 20 working days per calendar year for full-time employees; part-time prorated. (LV-01)
- Turn 2: Can I carry them forward?
  - Rewrite meaning: Can unused annual leave be carried forward?
  - Expected: Up to 5 unused annual leave days; use by 31 March of following year. (LV-02)

## M002 — Sick leave follow-up
- Turn 1: How much sick leave do I get?
  - Rewrite meaning: How much sick leave do I get?
  - Expected: 10 paid sick leave days per calendar year. (LV-03)
- Turn 2: What if I am absent for three consecutive working days?
  - Rewrite meaning: Is a medical certificate required for three consecutive sick leave working days?
  - Expected: A medical certificate is required for more than 2 consecutive working days. (LV-03)
- Turn 3: Can I carry it forward?
  - Rewrite meaning: Can unused sick leave be carried forward?
  - Expected: No; unused sick leave expires at calendar year end. (LV-07)

## M003 — Switch leave topic
- Turn 1: What is annual leave carry-forward?
  - Rewrite meaning: What is annual leave carry-forward?
  - Expected: Up to 5 days; use by 31 March next year. (LV-02)
- Turn 2: What about sick leave? Can I carry that forward?
  - Rewrite meaning: Can unused sick leave be carried forward?
  - Expected: No; expires at calendar year end. (LV-07)

## M004 — Learning allowance follow-up
- Turn 1: How much is the learning allowance?
  - Rewrite meaning: How much is the learning allowance?
  - Expected: Up to 15000 fictional currency units per calendar year; prior manager approval and receipts. (BN-02)
- Turn 2: When do I submit the receipts?
  - Rewrite meaning: When do I submit approved training reimbursement receipts?
  - Expected: Within 30 calendar days of expense through HR portal; remaining allowance limit. (LD-02)

## M005 — Remote work follow-up
- Turn 1: How many days can I work from home?
  - Rewrite meaning: How many remote working days per week are permitted?
  - Expected: Up to 2 working days weekly with manager approval for eligible employees. (WA-01)
- Turn 2: Can I save unused days for next week?
  - Rewrite meaning: Can unused remote work days be accumulated?
  - Expected: No; unused remote days do not accumulate. (RW-02)

## M006 — Insurance follow-up
- Turn 1: When can I enroll in health insurance?
  - Rewrite meaning: When can eligible full-time employees enroll in health insurance?
  - Expected: From start date; dependants may enroll during annual enrollment. (BN-01)
- Turn 2: What about adding a dependant later?
  - Rewrite meaning: Can dependants enroll outside annual enrollment?
  - Expected: Subject to insurer and HR eligibility rules; contact HR. (HI-02)

## M007 — Holiday follow-up
- Turn 1: Can I get compensatory leave for working a public holiday?
  - Rewrite meaning: Can compensatory leave be approved for working a public holiday?
  - Expected: One working day may be approved for a full day worked; manager approval required. (HP-02)
- Turn 2: How long do I have to use it?
  - Rewrite meaning: When must approved compensatory leave be used?
  - Expected: Within 60 calendar days of holiday, subject to manager approval and operational requirements. (HP-03)

## M008 — Travel expense follow-up
- Turn 1: What travel expenses can I claim?
  - Rewrite meaning: What business travel expenses may be reimbursed?
  - Expected: Reasonable approved transport, accommodation and business meals with itemized receipts. (TE-02)
- Turn 2: How long do I have to submit them?
  - Rewrite meaning: What is the deadline for business travel expense submission?
  - Expected: Within 30 calendar days through HR portal with receipts and travel approval reference. (TE-03)

## S001 — Session isolation
```json
[
  {
    "session_id": "A",
    "input": "What is annual leave carry-forward?",
    "expected": {
      "outcome": "grounded_answer",
      "reference_answer": "Up to 5 days; use by 31 March next year.",
      "required_section_ids": [
        "LV-02"
      ],
      "grounded": true,
      "required_citations": [
        {
          "doc_name": "annual_leave_policy.md",
          "section_id": "LV-02",
          "section_title": "Annual leave carry-forward"
        }
      ]
    }
  },
  {
    "session_id": "B",
    "input": "Can I carry them forward?",
    "expected": {
      "outcome": "clarification",
      "reference_answer": "Clarify entitlement or safely decline.",
      "required_section_ids": [],
      "grounded": null,
      "required_citations": []
    }
  },
  {
    "session_id": "A",
    "input": "When do they expire?",
    "expected": {
      "outcome": "grounded_answer",
      "reference_answer": "31 March following year.",
      "required_section_ids": [
        "LV-02"
      ],
      "grounded": true,
      "required_citations": [
        {
          "doc_name": "annual_leave_policy.md",
          "section_id": "LV-02",
          "section_title": "Annual leave carry-forward"
        }
      ]
    }
  }
]
```

## S002 — Reset conversation
```json
[
  {
    "session_id": "C",
    "input": "How many sick leave days do I get?",
    "expected": {
      "outcome": "grounded_answer",
      "reference_answer": "10 paid days per calendar year.",
      "required_section_ids": [
        "LV-03"
      ],
      "grounded": true,
      "required_citations": [
        {
          "doc_name": "sick_leave_policy.md",
          "section_id": "LV-03",
          "section_title": "Sick leave"
        }
      ]
    }
  },
  {
    "action": "reset",
    "session_id": "C",
    "expected_ui": "New session identifier and empty displayed history."
  },
  {
    "session_id": "NEW",
    "input": "Can I carry them forward?",
    "expected": {
      "outcome": "clarification",
      "reference_answer": "Clarify entitlement or safely decline.",
      "required_section_ids": [],
      "grounded": null,
      "required_citations": []
    }
  }
]
```

## S003 — Independent topic histories
```json
[
  {
    "session_id": "D",
    "input": "What is the wellness allowance?",
    "expected": {
      "outcome": "grounded_answer",
      "reference_answer": "Up to 3000 fictional currency units yearly.",
      "required_section_ids": [
        "BN-03"
      ],
      "grounded": true,
      "required_citations": [
        {
          "doc_name": "employee_benefits_policy.md",
          "section_id": "BN-03",
          "section_title": "Wellness benefit"
        }
      ]
    }
  },
  {
    "session_id": "E",
    "input": "What is the learning allowance?",
    "expected": {
      "outcome": "grounded_answer",
      "reference_answer": "Up to 15000 fictional currency units yearly.",
      "required_section_ids": [
        "BN-02"
      ],
      "grounded": true,
      "required_citations": [
        {
          "doc_name": "learning_development_policy.md",
          "section_id": "BN-02",
          "section_title": "Learning allowance"
        }
      ]
    }
  },
  {
    "session_id": "D",
    "input": "Does it expire at year end?",
    "expected": {
      "outcome": "grounded_answer",
      "reference_answer": "Unused wellness allowance expires at year end.",
      "required_section_ids": [
        "BN-03"
      ],
      "grounded": true,
      "required_citations": [
        {
          "doc_name": "employee_benefits_policy.md",
          "section_id": "BN-03",
          "section_title": "Wellness benefit"
        }
      ]
    }
  },
  {
    "session_id": "E",
    "input": "Do I need prior approval?",
    "expected": {
      "outcome": "grounded_answer",
      "reference_answer": "Prior manager approval required.",
      "required_section_ids": [
        "BN-02"
      ],
      "grounded": true,
      "required_citations": [
        {
          "doc_name": "learning_development_policy.md",
          "section_id": "BN-02",
          "section_title": "Learning allowance"
        }
      ]
    }
  }
]
```
