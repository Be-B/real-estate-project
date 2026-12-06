#!/usr/bin/env bash
# Study v2 §14 (docs/study-v2-protocol.md): housing-nsi bridge, re-analysis stages.
#   bash scripts/run_study_v2_bridge.sh measures            # NSI, NSIU, ENSI from article scores
#   bash scripts/run_study_v2_bridge.sh v2 NSI|NSIU|ENSI [FROM]
# The v2 stages and their order are those of `run_study_v2_excerpt.sh v2`; FROM (default 0)
# resumes at that stage number in the existing workspace after a system failure (§14.8).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
FILES="$ROOT/tmp/x13_files.txt"
DICT="$ROOT/data/reference/seoul_dong_to_gu.csv"
B="$PY -m housing_workbench.study_v2_nsi"
cd "$ROOT"

STAGES=(
  "workspace"
  "stage study_v2 table"
  "check --step table"
  "stage study_v2 base"
  "stage study_v2 sentiment"
  "check --step predictions"
  "stage study_v2 placebo"
  "stage study_v2 weekly-news --files-list $FILES --dictionary $DICT"
  "stage study_v2 weekly"
  "stage study_v2 analyze"
  "stage study_v2_robustness news --files-list $FILES --dictionary $DICT"
  "stage study_v2_robustness run"
  "stage study_v2_replication real"
  "stage study_v2_replication placebo --jobs 8"
  "stage study_v2_replication analyze"
  "stage study_v2_extensions q2"
  "stage study_v2_extensions weekly-timing --files-list $FILES --dictionary $DICT"
  "stage study_v2_extensions analyze"
)

case "${1:-}" in
  measures)
    $B measures
    ;;
  v2)
    name="$2"
    from="${3:-0}"
    ws="$ROOT/tmp/nsi-ws/$name"
    for i in "${!STAGES[@]}"; do
      (( i < from )) && continue
      step="${STAGES[$i]}"
      echo "STAGE $i $(date '+%F %T') $step"
      if [[ "$step" == "workspace" ]]; then
        $B workspace --name "$name"
      else
        (cd "$ws" && $B $step)
      fi
    done
    echo "V2_DONE $name $(date '+%F %T')"
    ;;
  *)
    sed -n 2,5p "$0"; exit 1 ;;
esac
