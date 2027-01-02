# Traceability

Where each rule comes from, and which tests prove it. Test names refer to files in `tests/`. `tests/test_docs.py` fails if this page and the rules drift apart. All data is synthetic.

## Compliance rules

The exact wording of each rule is in [`shop/rules.json`](../shop/rules.json), and the worked examples are in [the Slice 3](slices/slice-3_spec.md) and [Slice 4](slices/slice-4_spec.md) specs. `D-nnn` is a row in [the decision log](decisions.md). A source marked "default" was proposed by the agent; Graham reviewed all nine. The functions are in `shop/compliance.py`. The last column is a job in the seed data that shows the rule at work; J-108 shows R-09 once CB-10 is proposed for its line 1.

| Rule | Title | Source | Proposed by | Reviewed | Function | Tests | Seed job |
|------|-------|--------|-------------|----------|----------|-------|----------|
| R-01 | Weakest link | D-036 (Graham). Example: Tennant, Machine Design, 2006. | Graham | Graham, 2026-12-11 | `weakest_link` | `test_compliance.py::test_example_h_tennant_fails_at_5000`, `test_compliance.py::test_example_m_lower_device_rating_and_control_parts`, `test_compliance.py::test_no_power_circuit_parts_needs_review` | J-109 |
| R-02 | Unmarked ratings | D-036 (Graham). | Graham | Graham, 2026-12-11 | `unmarked_ratings` | `test_compliance.py::test_example_k_unknown_rating_needs_review`, `test_compliance.py::test_example_l_defaulted_rating_counts_and_is_flagged` | J-109, J-201 |
| R-03 | Meets the required rating | D-036 (Graham). | Graham | Graham, 2026-12-11 | `meets_required` | `test_compliance.py::test_example_h_tennant_fails_at_5000`, `test_compliance.py::test_example_i_10ka_relay_passes`, `test_compliance.py::test_example_k_known_rating_below_requirement_still_fails` | J-104, J-110 |
| R-04 | Listed or Recognized | D-041 (default). | Agent default | Graham, 2026-12-11 | `listed_or_recognized` | `test_compliance.py::test_example_n_ul_status`, `test_compliance.py::test_example_n_control_part_status_not_checked` | J-106 |
| R-05 | Rating envelope | D-042 (default). | Agent default | Graham, 2026-12-11 | `envelope` | `test_compliance.py::test_example_o_envelope_within_limits`, `test_compliance.py::test_example_o_envelope_exceeded`, `test_compliance.py::test_example_o_empty_switchboard_envelope` | J-107, J-120 |
| R-06 | Verified receipts | D-043 (default), D-028 (Graham). | Agent default | Graham, 2026-12-11 | `verified_receipts` | `test_compliance.py::test_example_p_pending_receipt_on_power_line`, `test_compliance.py::test_example_p_pending_receipt_on_control_line` | J-112 |
| R-07 | Revision agreement | D-044 (default). | Agent default | Graham, 2026-12-11 | `revision_agreement` | `test_compliance.py::test_example_q_revision_mismatches`, `test_compliance.py::test_example_q_no_bill_of_materials` | J-105, J-118 |
| R-08 | Tested combinations | D-038 (Graham). | Graham | Graham, 2026-12-11 | `tested_combinations` | `test_compliance.py::test_example_r_combination_rated`, `test_compliance.py::test_example_r_combination_rated_control_part_ignored` | J-111 |
| R-09 | Substituted protective devices | D-055 (default). | Agent default | Graham, 2026-12-11 | `substituted_devices` | `test_substitutions.py::test_example_v_r09_fails_and_approval_is_refused`, `test_substitutions.py::test_example_v_alternate_in_another_family_does_not_count` | J-108 |

No rule cites a clause of a UL standard. They are simplified rules, each reviewed by Graham, and the project's [limitations](limitations.md) say what that means.

## Values taken from standards

Graham supplied these from the standards' own text (D-080). They are in `seed_data/synthetic_shop/`.

| Value | Source | Test |
|-------|--------|------|
| UL 508A family: at most 1,000 V | UL 508A, 1.1 | `test_seed_data.py::test_standard_values_are_the_ones_graham_supplied` |
| UL 891 family: at most 1,000 V | UL 891, 1.1.1 | the same test |
| UL 891 family: at most 200,000 A | UL 891, 1.1.4 | the same test |
| Unmarked overload relay: 5,000 A | UL 508A, Table SB4.1 | the same test |
| Unmarked terminal block: 10,000 A | UL 508A, Table SB4.1 | the same test |

## Other rules the verdict depends on

| Rule | Source | Tests |
|------|--------|-------|
| Parts go to jobs by priority, then promised date, then job number | D-025 (Graham) | `test_coverage.py::test_example_c_higher_priority_claims_first`, `test_coverage.py::test_example_d_equal_priority_earlier_ship_date_first` |
| Dates count working days, at each work center's own hours | D-026, D-161, D-171 (Graham) | `test_coverage.py::test_example_g_weekend_coverage_starts_monday`, `test_schedule.py::test_example_4_a_closed_day_and_a_working_saturday` |
| A job with an unfixed compliance problem takes no work-center time from other jobs | D-224 (Graham) | `test_unfixed_compliance.py::test_example_1_the_ready_job_gets_the_time`, `test_unfixed_compliance.py::test_example_2_once_fixed_it_takes_its_turn` |
| An unverified receipt is not usable stock | D-028 (Graham) | `test_coverage.py::test_example_e_pending_failed_and_short` |
| A delivery's parts can be used from the next working day | D-221 (Graham) | `test_verification_day.py::test_example_1_parts_can_be_used_the_next_working_day`, `test_verification_day.py::test_example_3_a_delivery_verified_the_day_it_arrives_starts_work_that_day` |
| An overdue purchase order needs review | D-032 (default) | `test_coverage.py::test_example_f_overdue_purchase_order_needs_review` |
| A rule that is not reviewed can never pass a job | D-037 (Graham) | `test_compliance.py::test_example_j_unreviewed_rules_never_pass`, `test_compliance.py::test_unreviewed_rule_still_fails` |
| Changing a rule's wording voids its in-app approval | D-052 (default) | `test_rule_approval.py::test_changed_statement_voids_the_approval` |
| Approval is refused if the substitute would fail compliance | D-054 (default) | `test_substitutions.py::test_example_u_approval_refused_below_required_rating` |
| A part's label agrees with its rule's result | D-097 (default) | `test_part_problems.py::test_part_problems_agree_with_the_rules` |
| A request says beforehand why approval would be refused | D-101 (Graham) | `test_part_problems.py::test_request_names_the_refusal_before_anyone_decides` |
| Nobody approves their own request | D-094 (Graham) | `test_roles.py::test_requester_cannot_approve_their_own_request`, `test_roles.py::test_requester_can_reject_their_own_request` |
| The five verdicts and their order | D-056 (default) | `test_verdict.py::test_example_x_ready`, `test_verdict.py::test_example_x_at_risk`, `test_verdict.py::test_example_x_needs_review`, `test_verdict.py::test_example_x_blocked` |
| Every change made in the app is recorded, and the record cannot be edited there | D-057 (default) | `test_substitutions.py::test_audit_trail_records_each_change`, `test_substitutions.py::test_audit_records_cannot_be_changed_or_deleted` |
| The requesting roles do not allow deciding, and the engineer role does not allow requesting | D-059 (Graham) | `test_roles.py::test_buyer_cannot_decide`, `test_roles.py::test_engineer_cannot_request` |
