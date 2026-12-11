# Slice 3 plan: ratings and compliance rules

Spec: `docs/slices/slice-3_spec.md`. Decisions relied on: D-007, D-025, D-028, D-030, D-031, D-035, D-036 to D-048.

## Steps

1. Add `combination_rated` to `Component` with a migration, and accept it as an optional import column (D-038, D-047).
2. Write `shop/rules.json` with R-01 to R-08, every one unreviewed (D-037, D-040, D-048).
3. Write the tests from the spec's worked examples first, and watch them fail because the engine does not exist.
4. Build `shop/compliance.py`, a pure engine over the stored records and the Slice 2 coverage:
   - `load_rules()` reads the rule records.
   - `evaluate(as_of, rules=None)` returns every job's compliance; `job_compliance(job_number, as_of, rules=None)` returns one.
5. Add read-only views and serializers to `shop/api.py` and route them in `config/urls.py`.
6. Regenerate `openapi.yaml`.
7. Mutation-check the engine: break each rule on purpose, one at a time, and confirm a test fails.
8. Run the app against a scratch database with examples H and I and look at the API output.
9. Update the README: features, endpoints, rule review and known limitations.

## Files

- `shop/models.py`, `shop/migrations/0002_component_combination_rated.py`, `shop/importers.py`.
- `shop/rules.json` (new), `shop/compliance.py` (new), `shop/api.py`, `config/urls.py`.
- `openapi.yaml`: regenerated.
- `tests/compliance_data.py` (new): builders for the examples' records.
- `tests/test_compliance.py` (new): cases 1 to 14.
- `tests/test_compliance_api.py` (new): case 15.
- `tests/test_import.py`: case 16. Case 17 is the existing schema test.
- `README.md`, `docs/decisions.md`, and this plan and the spec.

## Tests mapped to cases

| Case | Test |
|------|------|
| 1 | `test_example_h_tennant_fails_at_5000` |
| 2 | `test_example_i_10ka_relay_passes` |
| 3 | `test_example_j_unreviewed_rules_never_pass`, `test_unreviewed_rule_still_fails` |
| 4 | `test_example_k_unknown_rating_needs_review`, `test_example_k_known_rating_below_requirement_still_fails`, `test_unknown_basis_ignores_a_stored_value` |
| 5 | `test_example_l_defaulted_rating_counts_and_is_flagged` |
| 6 | `test_example_m_lower_device_rating_and_control_parts`, `test_other_revisions_do_not_count` |
| 7 | `test_example_n_ul_status`, `test_example_n_control_part_status_not_checked` |
| 8 | `test_example_o_envelope_within_limits`, `test_example_o_envelope_exceeded`, `test_example_o_empty_switchboard_envelope`, `test_example_o_no_envelope_not_applicable`, `test_example_o_partial_envelope_on_other_family_within_limit`, `test_example_o_partial_envelope_on_other_family_is_checked` |
| 9 | `test_example_p_pending_receipt_on_power_line`, `test_example_p_pending_receipt_on_control_line` |
| 10 | `test_example_q_revision_mismatches`, `test_example_q_no_bill_of_materials` |
| 11 | `test_example_r_combination_rated`, `test_example_r_combination_rated_control_part_ignored` |
| 12 | `test_no_power_circuit_parts_needs_review` |
| 13 | `test_every_result_has_reasons`, `test_job_status_precedence`, `test_evaluate_covers_every_job_in_allocation_order`, `test_unknown_job_raises` |
| 14 | `test_rule_file_matches_engine`, `test_rules_reviewed_by_graham` |
| 15 | `test_job_compliance_endpoint`, `test_all_compliance_endpoint`, `test_rules_endpoint`, `test_as_of_defaults_to_today`, `test_endpoints_require_sign_in`, `test_unknown_job_is_404`, `test_bad_as_of_is_400` |
| 16 | `test_combination_rated_column_is_optional` |
| 17 | `test_committed_schema_is_up_to_date` (existing) |

## Departures from the plan

- The mutation check (step 7) broke the engine 35 ways. Four changes survived at first, and a test was added for each. They were: a stored SCCR on a part whose basis is unknown, a partial envelope within its limit, a design revision record at the wrong revision, and job order. All 35 are now caught.
- Step 8 used a scratch database outside the project, loaded with `seed_shop` from CSV files for examples H, I and R (with a drawing mismatch), and queried the running server with curl. The output matched the examples. It showed that R-02's pass reason said "marked" for a breaker rated by its interrupting rating, so the wording was changed.
- After the pull request merged, Graham approved all eight rules (D-049). The rules were marked reviewed, and the tests of the review gate now use their own unreviewed copy of the rules.
