# P14 synthetic HR policy corpus — handover

This is a proposed common assignment dataset, not real HR policy. Review and agree as a team before indexing. AI-assisted draft; disclose assistance and record who actually reviewed, adapted, implemented and tested it.

## Integration

Only index `data/hr_policies/*.md`. Each document has one H1 and H2 headings formatted `## SECTION-ID — Section title`. Preserve the section ID and title in `PolicyChunk`; use the document H1 or filename consistently for `doc_name`. The actual ingester has not been verified against this convention. Do not index this handover or UI test fixtures.

All 15 original mock section IDs and their exact policy paragraphs are preserved. Document names have changed because the original three documents are split across 12 files. Update any UI fixtures that assert document names. No relocation allowance or individual salary records are supplied; unsupported questions should not acquire invented answers. No actual employee data or credentials are included.
## Section mapping
| Section ID | File | Title |
|---|---|---|
| BN-01 | health_insurance_policy.md | Health insurance |
| BN-02 | learning_development_policy.md | Learning allowance |
| BN-03 | employee_benefits_policy.md | Wellness benefit |
| BN-04 | employee_benefits_policy.md | Expense submission |
| EB-01 | employee_benefits_policy.md | Wellness eligibility and documentation |
| EB-02 | employee_benefits_policy.md | Duplicate and unsupported claims |
| HI-01 | health_insurance_policy.md | Coverage and plan documents |
| HI-02 | health_insurance_policy.md | Enrollment changes |
| HI-03 | health_insurance_policy.md | Insurance claims |
| HP-01 | holiday_policy.md | Public holidays |
| HP-02 | holiday_policy.md | Work on a public holiday |
| HP-03 | holiday_policy.md | Compensatory leave usage |
| LA-01 | leave_application_policy.md | Request details and approval |
| LA-02 | leave_application_policy.md | Changing or cancelling leave |
| LA-03 | leave_application_policy.md | Overlapping leave requests |
| LD-01 | learning_development_policy.md | Eligible learning expenses |
| LD-02 | learning_development_policy.md | Training reimbursement |
| LD-03 | learning_development_policy.md | Training time |
| LV-01 | annual_leave_policy.md | Annual leave |
| LV-02 | annual_leave_policy.md | Annual leave carry-forward |
| LV-03 | sick_leave_policy.md | Sick leave |
| LV-04 | special_leave_policy.md | Unpaid leave |
| LV-05 | leave_application_policy.md | Leave applications |
| LV-06 | parental_leave_policy.md | Parental leave |
| LV-07 | sick_leave_policy.md | Sick leave carry-forward |
| LV-08 | annual_leave_policy.md | Annual leave approval and balance |
| LV-09 | annual_leave_policy.md | Annual leave encashment |
| PL-01 | parental_leave_policy.md | Adoption and caregiver eligibility |
| PL-02 | parental_leave_policy.md | Parental leave requests |
| PL-03 | parental_leave_policy.md | Return to work |
| RW-01 | remote_work_policy.md | Remote work eligibility |
| RW-02 | remote_work_policy.md | Changes to remote work schedule |
| SL-01 | sick_leave_policy.md | Sickness notification |
| SL-02 | sick_leave_policy.md | Sick leave exhaustion |
| SP-01 | special_leave_policy.md | Bereavement leave |
| SP-02 | special_leave_policy.md | Marriage leave |
| SP-03 | special_leave_policy.md | Special leave approval |
| TE-01 | travel_expense_policy.md | Business travel approval |
| TE-02 | travel_expense_policy.md | Eligible travel expenses |
| TE-03 | travel_expense_policy.md | Travel expense submission |
| TE-04 | travel_expense_policy.md | Travel exceptions |
| WA-01 | remote_work_policy.md | Hybrid work |
| WA-02 | working_hours_policy.md | Working hours |
| WA-03 | remote_work_policy.md | Remote work requests |
| WA-04 | remote_work_policy.md | Remote work security |
| WH-01 | working_hours_policy.md | Flexible work hours |
| WH-02 | working_hours_policy.md | Attendance and availability |
| WH-03 | working_hours_policy.md | Overtime |
