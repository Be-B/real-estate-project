"""Package LLM title-label results (improvement-protocol appendix B): aggregates only."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def _classifier_module():
    spec = importlib.util.spec_from_file_location(
        "package_news_classifier", ROOT / "scripts/package_news_classifier.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scores", type=Path, default=Path("data/processed/llm-tone-v1"))
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/llm_tone.json")
    )
    args = parser.parse_args()
    helper = _classifier_module()
    summary = json.loads((args.scores / "summary.json").read_text())
    agreement = json.loads((args.scores / "llm_agreement.json").read_text())
    index_path = args.scores / "district_month_index.csv"
    if (
        hashlib.sha256(index_path.read_bytes()).hexdigest()
        != summary["files"]["district_month_index.csv"]["sha256"]
    ):
        raise SystemExit("district_month_index.csv checksum does not match summary.json")
    index = pd.read_csv(index_path, dtype={"gu_code": str})
    fallback = index.loc[index.used_seoul_fallback]
    seoul = (
        index.groupby("month")
        .agg(seoul_articles=("seoul_count", "first"), fallback_rows=("used_seoul_fallback", "sum"))
        .join(fallback.groupby("month").news_tone.first().rename("seoul_tone"))
        .reset_index()
    )
    seoul["district_rows"] = 25 - seoul.pop("fallback_rows").astype(int)
    seoul = seoul.astype(object).where(seoul.notna(), None)
    usage = [entry["usage_tokens"] for entry in summary["collection"]]
    horizons = []
    for horizon in (24, 6, 12):
        block = helper._horizon(
            horizon,
            Path(f"artifacts/seoul-newsl-h{horizon}-models"),
            Path(f"artifacts/seoul-newsl-h{horizon}-research"),
            helper._PREVIOUS[horizon],
        )
        block["llm_vs_b0"] = block.pop("classifier_vs_b0")
        block["llm_vs_lexicon"] = block.pop("classifier_vs_lexicon")
        block["llm_vs_mean_baseline"] = block.pop("classifier_vs_mean_baseline")
        block["news_mae"] = [
            {
                "model": r["model"],
                "feature_group": r["feature_group"],
                "mae_pp_lexicon": r["mae_pp_lexicon"],
                "mae_pp_llm": r["mae_pp_classifier"],
            }
            for r in block["news_mae"]
        ]
        horizons.append(block)
    payload = {
        "schema": "llm_tone.v1",
        "protocol": "docs/improvement-protocol.md#부록-b-llm-논조-라벨링-2026-11-28-결과-계산-전-고정",
        "status": "exploratory",
        "measurement": summary["measurement"],
        "notice": summary["notice"],
        "limitations": summary["limitations"],
        "validated_direction_measure": False,
        "model": summary["model"],
        "prompt_sha256": summary["prompt_sha256"],
        "articles": summary["articles"],
        "usage_tokens": {
            "input": sum(u["input"] for u in usage),
            "output": sum(u["output"] for u in usage),
        },
        "index_stats": summary["index_stats"],
        "seoul_fallback_share": float(index.used_seoul_fallback.mean()),
        "llm_agreement": {k: agreement[k] for k in agreement if k != "sample"},
        "human_validation": {"sample_rows": 300, "labeled": False},
        "seoul_monthly": seoul.to_dict(orient="records"),
        "horizons": horizons,
        "original_text_public": False,
    }
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"LLM 논조 결과 저장: {args.output}")


if __name__ == "__main__":
    main()
