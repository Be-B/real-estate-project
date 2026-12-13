"""Per-question selection and its fixes (docs/proposal-run-plan.md 보충 9, post hoc, exploratory).

Steps: 12c_rules_lagged (12b rules with signals shifted back), b_own_data (the same rules on the
loss-pattern analysis's own district-month table), cluster_match (label-matched comparison of the
two cluster assignments behind stage 11), selected (headline numbers read from each analysis's own
result files, without recomputation). Frozen code and existing result folders are not changed.
"""
