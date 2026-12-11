# Slice 4 plan: substitutions, roles and the release verdict

Spec: `docs/slices/slice-4_spec.md`. Decisions relied on: D-007, D-030, D-036, D-037, D-045, D-049, D-050 to D-061.

## Steps

1. Models: `SubstitutionRequest`, `RuleApproval` and `AuditEvent` in `shop`, with a migration; the roles as groups through a data migration.
2. Add R-09 to `shop/rules.json`, unreviewed.
3. Write the tests from the spec's worked examples first, and watch them fail.
4. `shop/roles.py`: role names, `has_role`, and a permission class. `assign_role` management command.
5. Engines take a substitution overlay: coverage and compliance use approved substitutes in place of the original part, or a given overlay for the "after" view. `load_rules` counts in-app approvals.
6. `shop/verdict.py`: the release verdict. `shop/substitutions.py`: create, approve and reject, with the audit trail.
7. API views and routes; regenerate `openapi.yaml`.
8. Mutation-check, run the app against a scratch database, update the README.

## Files

- `shop/models.py`, `shop/migrations/0003_*.py`, `accounts/migrations/0002_roles.py`.
- `shop/rules.json`, `shop/roles.py` (new), `shop/audit.py` (new), `shop/substitutions.py` (new), `shop/verdict.py` (new), `shop/coverage.py`, `shop/compliance.py`, `shop/api.py`, `config/urls.py`.
- `shop/management/commands/assign_role.py` (new).
- `openapi.yaml`: regenerated.
- `tests/compliance_data.py`, `tests/test_substitutions.py` (new), `tests/test_verdict.py` (new), `tests/test_roles.py` (new), `tests/test_rule_approval.py` (new), and the existing rule-file tests.
- `README.md`, `docs/decisions.md`, and this plan and the spec.

## Tests mapped to cases

| Case | Test |
|------|------|
| 1 | `test_example_s_request_shows_before_and_after`, `test_example_s_approval_makes_a_deviation` |
| 2 | `test_example_t_rejection_changes_nothing` |
| 3 | `test_example_u_approval_refused_below_required_rating` |
| 4 | `test_example_v_alternate_breaker_needs_rule_approval`, `test_example_v_r09_fails_and_approval_is_refused`, `test_example_v_alternate_in_another_family_does_not_count`, `test_example_i_10ka_relay_passes` (R-09 not applicable) |
| 5 | `test_rule_approver_approves_an_unreviewed_rule`, `test_changed_statement_voids_the_approval`, `test_reviewed_rule_cannot_be_approved_again`, `test_unknown_rule_is_404` |
| 6 | `test_example_w_substitute_supply_is_claimed` |
| 7 | `test_example_x_ready`, `test_example_x_at_risk`, `test_example_x_needs_review`, `test_example_x_blocked`, `test_short_supply_blocks_even_when_compliance_passes`, `test_supply_needs_review_alone_gives_needs_review`, `test_deviation_at_another_revision_is_not_in_force`, `test_every_job_gets_a_verdict_with_reasons`, `test_unknown_job_raises` |
| 8 | `test_buyer_cannot_decide`, `test_engineer_cannot_request`, `test_requesters_can_request`, `test_other_roles_cannot_request`, `test_only_a_rule_approver_can_approve`, `test_user_with_no_role_can_read_but_not_write`, `test_reads_need_sign_in`, `test_role_groups_exist` |
| 9 | `test_bad_requests_are_refused`, `test_line_at_another_revision_is_refused`, `test_one_active_request_per_line`, `test_decisions_need_a_requested_request_and_a_reason` |
| 10 | `test_audit_trail_records_each_change`, `test_audit_records_cannot_be_changed_or_deleted`, `test_rule_approver_approves_an_unreviewed_rule` |
| 11 | `test_assign_role_adds_and_removes`, `test_assign_role_refuses_unknown_user_or_role` |
| 12 | `test_rules_reviewed_by_graham`, `test_rule_file_matches_engine` |
| 13 | the API tests above, and `test_request_detail_and_list` |
| 14 | `test_committed_schema_is_up_to_date` (existing) |

## Departures from the plan

- The roles live in `accounts/roles.py` rather than `shop/roles.py`, beside the user model. The workflow checks are in `shop/workflow.py`, and the overlay of substitutions in `shop/deviations.py`.
- The mutation check broke the new code 34 ways. Three changes survived at first: the "before" view including the request itself, a supply-only needs review, and a deviation at an old revision counting. A test was added for each, and all 34 are now caught.
- The schema generator warned about two names, so the substitution status enum is named in `SPECTACULAR_SETTINGS` and the list endpoint has its own operation ID.
- The live run used a scratch database outside the project, loaded with `seed_shop` and roles given with `assign_role`. Examples S and V and a refused approval were walked through with curl as a buyer, an engineer and a rule approver, and the results matched the spec.
- After review, Graham agreed that the planner and production supervisor may also raise substitution requests (D-059, superseding D-053). The README now lists the gap that a deviation is not sent back to the ERP.
- Graham asked for each rule to name who proposed it, so a production manager knows whom to ask (D-060). He also chose to send approved deviations back to the ERP in a later slice (D-061).
