import hashlib
import json
from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest
from test_validation import historical_panel

from housing_workbench import youtube_sentiment as sentiment
from housing_workbench.artifacts import load_bundle
from housing_workbench.cli import main

NOW = datetime(2026, 11, 28, tzinfo=UTC)


class FakeScorer:
    """Config order deliberately differs from the conventional positive/neutral/negative."""

    id2label = {0: "negative", 1: "positive", 2: "neutral"}
    metadata = {"device": "cpu", "torch": "test", "transformers": "test"}

    def __call__(self, texts):
        rows = []
        for text in texts:
            if "good" in text:
                rows.append([0.1, 0.8, 0.1])
            elif "bad" in text:
                rows.append([0.7, 0.1, 0.2])
            else:
                rows.append([0.2, 0.2, 0.6])
        return np.array(rows)


def comment(index, published, updated=None, text="neutral words"):
    return {
        "comment_id": f"c{index:05d}",
        "video_id": f"v{index % 3}",
        "published_at": published,
        "updated_at": updated or published,
        "text": text,
    }


def write_corpus(root, rows, *, complete=True, expires=NOW + timedelta(days=10), files=None):
    root.mkdir(parents=True)
    (root / "comments").mkdir()
    (root / "manifest.json").write_text(
        json.dumps(
            {
                "source": "housing_workbench.youtube_corpus.v1",
                "collected_at": "2026-11-27T00:00:00+00:00",
                "delete_or_refresh_by": expires.isoformat(),
                "source_period": {"start": "2020-01", "end": "2020-03"},
                "complete": complete,
            }
        )
    )
    payloads = files or [("collected", rows), ("unavailable", [])]
    for number, (status, chunk) in enumerate(payloads):
        (root / "comments" / f"{number:03d}.json").write_text(
            json.dumps(
                {
                    "source": "housing_workbench.youtube_corpus.v1",
                    "collected_at": "2026-11-27T00:00:00+00:00",
                    "delete_or_refresh_by": expires.isoformat(),
                    "query": {"video_id": f"v{number}", "max_pages": 2},
                    "status": status,
                    "rows": chunk,
                    "complete": True,
                    "pages": 1,
                    "row_count": len(chunk),
                }
            )
        )
    return root


def scored_frame(rows):
    return sentiment.score_comments(pd.DataFrame(rows), scorer=FakeScorer())


def test_load_dedupes_and_skips_unavailable_files(tmp_path):
    rows = [comment(1, "2020-01-05T00:00:00+00:00"), comment(2, "2020-01-06T00:00:00+00:00")]
    root = write_corpus(
        tmp_path / "corpus",
        rows,
        files=[("collected", rows), ("collected", rows[:1]), ("unavailable", [])],
    )
    frame = sentiment.load_corpus_comments(root, now=NOW)
    assert frame.comment_id.tolist() == ["c00001", "c00002"]
    summary = frame.attrs["load_summary"]
    assert summary["duplicate_comment_rows_removed"] == 1
    assert summary["files_by_status"] == {"collected": 2, "unavailable": 1, "failed": 0}


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"complete": False}, "완료되지"),
        ({"expires": NOW - timedelta(seconds=1)}, "보존 기한"),
    ],
)
def test_incomplete_or_expired_corpus_is_refused(tmp_path, options, message):
    root = write_corpus(tmp_path / "corpus", [comment(1, "2020-01-05T00:00:00+00:00")], **options)
    with pytest.raises(ValueError, match=message):
        sentiment.load_corpus_comments(root, now=NOW)


def test_expired_comment_file_is_refused_even_if_manifest_is_current(tmp_path):
    root = write_corpus(tmp_path / "corpus", [comment(1, "2020-01-05T00:00:00+00:00")])
    path = root / "comments" / "000.json"
    payload = json.loads(path.read_text())
    payload["delete_or_refresh_by"] = (NOW - timedelta(days=1)).isoformat()
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="보존 기한"):
        sentiment.load_corpus_comments(root, now=NOW)


def test_probability_columns_follow_config_id2label_not_position():
    scored = scored_frame(
        [
            comment(1, "2020-01-05T00:00:00+00:00", text="good"),
            comment(2, "2020-01-05T00:00:00+00:00", text="bad"),
        ]
    )
    assert scored.p_positive.tolist() == pytest.approx([0.8, 0.1])
    assert scored.p_negative.tolist() == pytest.approx([0.1, 0.7])
    assert scored.polarity.tolist() == pytest.approx([0.7, -0.6])
    assert scored.model_label.tolist() == ["positive", "negative"]


def test_invalid_label_map_or_probabilities_are_rejected():
    class Wrong(FakeScorer):
        id2label = {0: "LABEL_0", 1: "LABEL_1", 2: "LABEL_2"}

    frame = pd.DataFrame([comment(1, "2020-01-05T00:00:00+00:00")])
    with pytest.raises(ValueError, match="라벨"):
        sentiment.score_comments(frame, scorer=Wrong())

    class NotProbabilities(FakeScorer):
        def __call__(self, texts):
            return np.ones((len(texts), 3))

    with pytest.raises(ValueError, match="확률"):
        sentiment.score_comments(frame, scorer=NotProbabilities())


def test_month_uses_seoul_calendar_boundary():
    placed = sentiment.assign_months(
        pd.DataFrame(
            [
                comment(1, "2020-01-31T16:00:00Z"),
                comment(2, "2020-01-31T14:59:59Z"),
            ]
        )
    )
    assert placed.month.tolist() == ["2020-02", "2020-01"]
    assert not placed.edited_after_month.any()


def test_comments_edited_in_a_later_month_are_excluded_and_counted():
    rows = [comment(i, "2020-01-10T00:00:00+00:00", text="good") for i in range(5)]
    # 2020-01-31T15:00Z is already February in Seoul.
    rows.append(comment(9, "2020-01-10T00:00:00+00:00", "2020-01-31T15:00:00Z", text="bad"))
    rows.append(comment(10, "2020-01-10T00:00:00+00:00", "2020-01-31T14:00:00Z", text="good"))
    index = sentiment.monthly_index(scored_frame(rows), ["2020-01"])
    assert index.yt_comment_count.tolist() == [6]
    assert index.yt_tone.tolist() == pytest.approx([0.7])
    assert index.attrs["summary"]["excluded_edited_after_month"] == 1


def test_minimum_comment_gate_withholds_tone():
    rows = [comment(i, "2020-01-10T00:00:00+00:00", text="good") for i in range(4)]
    rows += [comment(10 + i, "2020-02-10T00:00:00+00:00", text="bad") for i in range(5)]
    index = sentiment.monthly_index(scored_frame(rows), ["2020-01", "2020-02", "2020-03"])
    assert index.month.tolist() == ["2020-01", "2020-02", "2020-03"]
    assert index.yt_comment_count.tolist() == [4, 5, 0]
    assert index.yt_available.tolist() == [0, 1, 0]
    assert np.isnan(index.yt_tone[0]) and np.isnan(index.yt_tone[2])
    assert index.yt_tone[1] == pytest.approx(-0.6)
    assert index.attrs["summary"]["available_months"] == ["2020-02"]


def labeled(counts):
    rows, number = [], 0
    for label, count in counts.items():
        for _ in range(count):
            rows.append(
                {
                    "comment_id": f"c{number:05d}",
                    "published_at": "2020-01-10T00:00:00+00:00",
                    "updated_at": "2020-01-10T00:00:00+00:00",
                    "text": f"text {number}",
                    "model_label": label,
                    "polarity": 0.0,
                }
            )
            number += 1
    return pd.DataFrame(rows)


def test_labeling_sample_is_deterministic_stratified_and_capped():
    frame = labeled({"positive": 500, "neutral": 50, "negative": 1000})
    first = sentiment.labeling_sample(frame)
    assert len(first) == 300
    assert first.model_label.value_counts().to_dict() == {
        "positive": 125,
        "negative": 125,
        "neutral": 50,
    }
    assert first.comment_id.is_unique
    assert list(first.columns) == [
        "comment_id",
        "month",
        "text",
        "model_label",
        "polarity",
        "human_label",
    ]
    assert first.human_label.eq("").all()
    pd.testing.assert_frame_equal(first, sentiment.labeling_sample(frame))
    assert set(first.comment_id) != set(sentiment.labeling_sample(frame, seed=1).comment_id)
    assert len(sentiment.labeling_sample(labeled({"positive": 7, "negative": 3}))) == 10
    even = sentiment.labeling_sample(labeled({"positive": 200, "neutral": 200, "negative": 200}))
    assert even.model_label.value_counts().tolist() == [100, 100, 100]


def predictions(y1_error=1.0, b1_error=2.0):
    rows = []
    for month in ("2023-07", "2023-08", "2023-09"):
        for gu in ("11110", "11680"):
            for group, error in (("B1", b1_error), ("Y1", y1_error)):
                rows.append(
                    {
                        "gu_code": gu,
                        "month": month,
                        "model": "선형회귀",
                        "feature_group": group,
                        "y_true": 1.0,
                        "y_pred": 1.0 + error,
                    }
                )
    rows.append({**rows[0], "model": "과거 평균", "feature_group": "baseline"})
    return pd.DataFrame(rows)


def test_y1_vs_b1_negative_difference_favors_y1():
    result = sentiment.y1_vs_b1_differences(predictions(), block_months=6, seed=42)
    [model] = result["models"]
    assert model["model"] == "선형회귀"
    assert model["paired_rows"] == 6
    assert model["mean_error_difference_pp"] == pytest.approx(-1.0)
    assert model["interpretation"] == "negative_favors_Y1"
    assert model["mae_pp"] == {"B1": pytest.approx(2.0), "Y1": pytest.approx(1.0)}
    assert model["status"] == "insufficient_blocks" and model["ci_95"] is None
    worse = sentiment.y1_vs_b1_differences(predictions(3.0, 2.0), block_months=6, seed=42)
    assert worse["models"][0]["interpretation"] == "positive_favors_B1"


def test_y1_vs_b1_requires_identical_keys_and_truth():
    shifted = predictions()
    shifted.loc[shifted.feature_group.eq("Y1"), "month"] = shifted.month.replace(
        {"2023-09": "2023-10"}
    )
    with pytest.raises(ValueError, match="같은 구·월·정답"):
        sentiment.y1_vs_b1_differences(shifted, block_months=6, seed=42)
    truth = predictions()
    truth.loc[truth.feature_group.eq("Y1"), "y_true"] = 5.0
    with pytest.raises(ValueError, match="같은 구·월·정답"):
        sentiment.y1_vs_b1_differences(truth, block_months=6, seed=42)


def test_score_youtube_cli_keeps_text_out_of_public_and_score_files(tmp_path, monkeypatch, capsys):
    secrets = [f"SECRET-COMMENT-{i} good" for i in range(6)]
    rows = [comment(i, "2020-01-10T00:00:00+00:00", text=text) for i, text in enumerate(secrets)]
    rows.append(comment(99, "2020-02-10T00:00:00+00:00", text="SECRET-COMMENT-99 bad"))
    corpus = write_corpus(tmp_path / "corpus", rows, expires=datetime.now(UTC) + timedelta(days=5))
    monkeypatch.setattr(sentiment, "load_pinned_scorer", FakeScorer)
    output = tmp_path / "scores"
    args = [
        "score-youtube",
        "--corpus",
        str(corpus),
        "--output",
        str(output),
        "--start",
        "2020-01",
        "--end",
        "2020-03",
    ]
    assert main(args) == 0
    assert "SECRET-COMMENT" not in capsys.readouterr().out
    for name in ("comment_scores.csv", "monthly_index.csv", "summary.json"):
        assert "SECRET-COMMENT" not in (output / name).read_text()
    assert "SECRET-COMMENT" in (output / "labeling_sample.csv").read_text()
    scores = pd.read_csv(output / "comment_scores.csv")
    assert "text" not in scores and len(scores) == 7
    index = pd.read_csv(output / "monthly_index.csv")
    assert index.yt_available.tolist() == [1, 0, 0]
    assert "c00001" not in (output / "monthly_index.csv").read_text()
    summary = json.loads((output / "summary.json").read_text())
    assert summary["measurement"] == "unvalidated_crosslingual_sentiment_proxy"
    assert summary["validated_housing_optimism"] is False
    assert summary["model"]["revision"] == sentiment.MODEL_REVISION
    assert summary["model"]["label_map"] == {"0": "negative", "1": "positive", "2": "neutral"}
    assert summary["runtime"]["device"] == "cpu"
    assert summary["corpus"]["manifest_sha256"]
    assert summary["coverage"]["months_available"] == 1
    assert main(args) == 1
    assert "이미 있습니다" in capsys.readouterr().err


def youtube_bundle(tmp_path):
    panel = historical_panel()
    panel["news_tone"] = 0.1
    panel["news_count"] = 50
    csv = tmp_path / "panel.csv"
    panel.to_csv(csv, index=False)
    parent = tmp_path / "parent"
    assert (
        main(
            [
                "import-panel",
                "--csv",
                str(csv),
                "--source",
                "독립 합성 테스트 fixture",
                "--run-id",
                "yt-parent",
                "--output",
                str(parent),
            ]
        )
        == 0
    )
    months = pd.period_range("2015-01", "2023-12", freq="M").astype(str)
    index = pd.DataFrame(
        {
            "month": months,
            "yt_tone": [((i % 7) - 3) / 10 for i in range(len(months))],
            "yt_comment_count": 12,
            "yt_available": 1,
        }
    )
    index.loc[0, ["yt_tone", "yt_comment_count", "yt_available"]] = [np.nan, 3, 0]
    scores = tmp_path / "scores"
    scores.mkdir()
    index.to_csv(scores / "monthly_index.csv", index=False)
    summary = {
        "measurement": sentiment.MEASUREMENT,
        "model": {"id": sentiment.MODEL_ID, "revision": sentiment.MODEL_REVISION},
        "runtime": {"device": "cpu"},
        "coverage": {"min_comments": 5},
        "files": {
            "monthly_index.csv": {
                "sha256": hashlib.sha256((scores / "monthly_index.csv").read_bytes()).hexdigest()
            }
        },
    }
    (scores / "summary.json").write_text(json.dumps(summary))
    joined = tmp_path / "joined"
    command = [
        "import-youtube",
        "--bundle",
        str(parent),
        "--index",
        str(scores / "monthly_index.csv"),
        "--summary",
        str(scores / "summary.json"),
        "--run-id",
        "yt-joined",
        "--output",
        str(joined),
    ]
    return joined, scores, command


def test_import_youtube_broadcasts_months_and_round_trips(tmp_path, capsys):
    joined, scores, command = youtube_bundle(tmp_path)
    assert main(command) == 0
    bundle = load_bundle(joined)
    panel = bundle.panel
    assert panel.groupby("month").yt_tone.nunique(dropna=False).max() == 1
    before = panel.loc[panel.month.lt("2015-01")]
    assert before.yt_available.eq(0).all() and before.yt_comment_count.eq(0).all()
    assert before.yt_tone.isna().all()
    first = panel.loc[panel.month.eq("2015-01")]
    assert first.yt_available.eq(0).all() and first.yt_comment_count.eq(3).all()
    observed = panel.loc[panel.month.eq("2015-02")]
    assert observed.yt_available.eq(1).all() and len(observed) == 2
    aux = bundle.manifest["youtube_aux"]
    assert aux["measurement"] == "unvalidated_crosslingual_sentiment_proxy"
    assert aux["original_text_public"] is False
    assert aux["summary_sha256"] and aux["revision"] == sentiment.MODEL_REVISION
    assert len(aux["coverage_months"]) == 108 and len(aux["available_months"]) == 107
    assert any("YouTube" in name for name in bundle.manifest["source_names"])
    assert bundle.manifest["parent_run_id"] == "yt-parent"
    assert main(command) == 1
    assert "이미 있습니다" in capsys.readouterr().err


def test_import_youtube_refuses_a_changed_index(tmp_path, capsys):
    joined, scores, command = youtube_bundle(tmp_path)
    with (scores / "monthly_index.csv").open("a") as file:
        file.write("2024-01,0.1,10,1\n")
    assert main(command) == 1
    assert "checksum" in capsys.readouterr().err
    assert not joined.exists()


def test_train_with_youtube_features_records_paired_y1_comparison(tmp_path):
    pytest.importorskip("sklearn")
    pytest.importorskip("xgboost")
    joined, _, command = youtube_bundle(tmp_path)
    assert main(command) == 0
    output = tmp_path / "trained"
    assert (
        main(
            [
                "train",
                "--bundle",
                str(joined),
                "--test-start",
                "2023-01",
                "--test-end",
                "2023-06",
                "--horizon",
                "6",
                "--origin-start",
                "2016-01",
                "--youtube-features",
                "--run-id",
                "yt-trained",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    bundle = load_bundle(output)
    experiment = bundle.manifest["experiment"]
    assert experiment["origin_start"] == "2016-01"
    assert experiment["youtube_coverage"]["status"] == "included"
    assert "Y1" in set(bundle.metrics.feature_group)
    comparison = experiment["youtube_comparison"]
    assert {row["model"] for row in comparison["models"]} == {
        "선형회귀",
        "랜덤포레스트",
        "XGBoost",
    }
    assert all(row["block_months"] == 6 for row in comparison["models"])
    assert bundle.manifest["youtube_aux"]["measurement"] == sentiment.MEASUREMENT
