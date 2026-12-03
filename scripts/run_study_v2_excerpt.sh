#!/usr/bin/env bash
# Study v2 §13 (docs/study-v2-protocol.md): title + excerpt measure, re-analysis stages.
#   bash scripts/run_study_v2_excerpt.sh measures      # corpus check, T, T15, bridge
#   bash scripts/run_study_v2_excerpt.sh v2 T|D|B       # every v2 news stage on that measure
#   bash scripts/run_study_v2_excerpt.sh c2news         # §13.3 C2 news arm (T15)
#   bash scripts/run_study_v2_excerpt.sh v1             # v1 RQ1–RQ3 on T (appendix-J setup)
# The DL measure: python -m housing_workbench.study_v2_excerpt dl-train / dl-score.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
FILES="$ROOT/tmp/x13_files.txt"
DICT="$ROOT/data/reference/seoul_dong_to_gu.csv"
X="$PY -m housing_workbench.study_v2_excerpt"
cd "$ROOT"

measure_dir() {
  case "$1" in
    T) echo data/processed/direction-x13-tfidf ;;
    D) echo data/processed/direction-x13-dl ;;
    B) echo data/processed/direction-x13-bridge ;;
    *) echo "unknown measure $1" >&2; exit 1 ;;
  esac
}

case "${1:-}" in
  measures)
    $X corpus
    $X tfidf --name T
    $X tfidf --name T15
    $X bridge
    ;;
  v2)
    ws="$($X workspace --name "$2" --measure "$(measure_dir "$2")")"
    cd "$ws"
    $PY -m housing_workbench.study_v2 table
    $PY -m housing_workbench.study_v2 base
    $PY -m housing_workbench.study_v2 sentiment
    $PY -m housing_workbench.study_v2 placebo
    $PY -m housing_workbench.study_v2 weekly-news --files-list "$FILES" --dictionary "$DICT"
    $PY -m housing_workbench.study_v2 weekly
    $PY -m housing_workbench.study_v2 analyze
    $PY -m housing_workbench.study_v2_robustness news --files-list "$FILES" --dictionary "$DICT"
    $PY -m housing_workbench.study_v2_robustness run
    $PY -m housing_workbench.study_v2_replication real
    $PY -m housing_workbench.study_v2_replication placebo --jobs 8
    $PY -m housing_workbench.study_v2_replication analyze
    $PY -m housing_workbench.study_v2_extensions q2
    $PY -m housing_workbench.study_v2_extensions weekly-timing --files-list "$FILES" --dictionary "$DICT"
    $PY -m housing_workbench.study_v2_extensions analyze
    echo "V2_DONE $2"
    ;;
  c2news)
    $X c2news --jobs 8
    ;;
  v1)
    # Appendix-J pipeline with the §13 T title scores (body index output is not used).
    NEWS=$(tr "\n" " " < "$FILES")
    $PY -m housing_workbench.wide_news index --files $NEWS --body-dir data/raw/bigkinds-wide/body \
      --dictionary "$DICT" --title-scores data/processed/direction-x13-tfidf/title_scores_private.csv \
      --output data/processed/x13-v1-index
    $PY -m housing_workbench.wide_news panel --bundle artifacts/seoul-full-news-v1-panel \
      --index-dir data/processed/x13-v1-index --measure title --run-id seoul-x13t-v1-panel \
      --output artifacts/seoul-x13t-v1-panel
    for spec in "24 2024-10" "6 2026-04" "12 2025-10"; do
      set -- $spec
      $PY -m housing_workbench.cli train --bundle artifacts/seoul-x13t-v1-panel \
        --test-start 2022-01 --test-end "$2" --horizon "$1" --reporting-lag 1 --rolling-folds 5 \
        --rolling-months 6 --feature-ablation --topic-tokenizer kiwi --news-files $NEWS \
        --run-id "seoul-x13t-h$1-models" --output "artifacts/seoul-x13t-h$1-models"
      $PY -m housing_workbench.cli analyze --bundle "artifacts/seoul-x13t-h$1-models" \
        --topic-tokenizer kiwi --news-files $NEWS --run-id "seoul-x13t-h$1-research" \
        --output "artifacts/seoul-x13t-h$1-research"
      echo "DONE v1 h=$1"
    done
    $PY -m housing_workbench.wide_news placebo --bundle artifacts/seoul-x13t-v1-panel \
      --models artifacts/seoul-x13t-h6-models --output data/processed/x13/v1_placebo_h6.json
    $X v1-rq3
    echo "V1_DONE"
    ;;
  *)
    sed -n 2,7p "$0"; exit 1 ;;
esac
