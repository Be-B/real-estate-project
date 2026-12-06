import json

import numpy as np
import pandas as pd
import pytest

from housing_workbench import study_v2 as v2
from housing_workbench import study_v2_nsi as b
from housing_workbench.direction_classifier import build_index
from housing_workbench.districts import DISTRICTS


def _scores():
    return pd.DataFrame(
        {
            "article_id": ["a", "b", "c", "d", "e"],
            "p_rel": [0.9, 0.8, 0.79, 0.95, 0.85],
            "p_cur": [0.6, 0.2, 0.9, 0.7, 0.1],
            "p_fut": [0.6, 0.7, 0.9, 0.1, 0.2],
            "p_pos": [0.7, 0.1, 0.5, 0.2, 0.4],
            "p_neu": [0.2, 0.2, 0.3, 0.2, 0.4],
            "p_neg": [0.1, 0.7, 0.2, 0.6, 0.2],
        }
    )


def test_article_labels_follow_housing_nsi_rule():
    labels = b.article_labels(_scores(), tau=0.8)
    assert labels.relevant.tolist() == [True, True, False, True, True]
    time = [None if pd.isna(t) else t for t in labels.time]
    assert time == ["현재+미래", "미래", None, "현재", "현재"]
    # e ties 긍정 and 중립 at 0.4: argmax keeps the first (긍정), as in housing-nsi.
    assert labels.sentiment.tolist() == ["긍정", "부정", "긍정", "부정", "긍정"]
    assert labels.s.tolist() == [1.0, -1.0, 1.0, -1.0, 1.0]


def test_measure_masks():
    labels = b.article_labels(_scores(), tau=0.8)
    assert b.measure_mask(labels, "NSI").tolist() == [True, True, False, True, True]
    assert b.measure_mask(labels, "NSIU").all()
    assert b.measure_mask(labels, "ENSI").tolist() == [True, True, False, False, False]
    with pytest.raises(ValueError):
        b.measure_mask(labels, "CNSI")


def test_raw_index_is_positive_minus_negative_over_all():
    s = pd.Series([1.0, 1.0, 0.0, -1.0, 0.0])
    assert b.raw_index(s) == pytest.approx((2 - 1) / 5)


def _scope():
    gu1, gu2 = list(DISTRICTS.values())[:2]
    rows = []
    for k in range(11):  # gu1 gets 11 articles in 2020-01, gu2 only 1
        rows.append((f"x{k}", "2020-01-03", "2020-01", (gu1,)))
    rows.append(("y0", "2020-01-20", "2020-01", (gu2,)))
    rows.append(("z0", "2020-01-25", "2020-01", ()))
    frame = pd.DataFrame(rows, columns=["article_id", "published_at", "month", "gu_mentions"])
    frame["title"] = "t"
    return frame


def test_measure_scope_and_index_fallback():
    scope = _scope()
    gu1 = ["긍정", "긍정", "중립", "부정", "긍정", "중립", "중립", "긍정", "부정", "긍정", "부정"]
    labels = pd.DataFrame(
        {
            "article_id": scope.article_id,
            "relevant": [True] * 10 + [False, True, True],
            "time": ["현재"] * 13,
            "sentiment": [*gu1, "부정", "중립"],
        }
    )
    labels["s"] = labels.sentiment.map(b.POLARITY)
    part = b.measure_scope(scope, labels, "NSI")
    assert part.article_id.tolist() == [*(f"x{k}" for k in range(10)), "y0", "z0"]
    index, _ = build_index(part, ["2020-01"])
    rows = index.set_index("gu_code")
    codes = list(DISTRICTS)
    # gu1: 10 relevant articles (original monthly rule: >= 10) → own mean;
    # gu2: 1 article → Seoul value, flagged.
    own = (1 + 1 + 0 - 1 + 1 + 0 + 0 + 1 - 1 + 1) / 10
    assert rows.loc[codes[0], "news_tone"] == pytest.approx(own)
    assert rows.loc[codes[0], "news_count"] == 10
    assert not rows.loc[codes[0], "used_seoul_fallback"]
    seoul = (own * 10 - 1 + 0) / 12
    assert rows.loc[codes[1], "news_tone"] == pytest.approx(seoul)
    assert rows.loc[codes[1], "used_seoul_fallback"]
    assert rows.loc[codes[1], "news_count"] == 1
    assert rows.loc[codes[0], "seoul_tone"] == pytest.approx(seoul)
    missing = labels.iloc[:-1]
    with pytest.raises(ValueError):
        b.measure_scope(scope, missing, "NSI")


def test_seoul_reproduction_detects_difference():
    index = pd.DataFrame(
        {"month": ["2020-01", "2020-01", "2020-02"], "seoul_tone": [0.2, 0.2, -0.1],
         "seoul_count": [10, 10, 4]}
    )  # fmt: skip
    monthly = pd.DataFrame({"month": ["2020-01", "2020-02"], "nsi_raw": [0.2, -0.1],
                            "nsi_n": [10, 4]})  # fmt: skip
    assert b.seoul_reproduction(index, monthly, "NSI")["passed"]
    monthly.loc[1, "nsi_n"] = 5
    assert not b.seoul_reproduction(index, monthly, "NSI")["passed"]


def test_scope_round_trip_keeps_tuples(tmp_path):
    scope = _scope().assign(polarity=0.0)
    b.write_scope(scope, tmp_path / "s.parquet")
    back = b.read_scope(tmp_path / "s.parquet")
    assert back.gu_mentions.tolist() == scope.gu_mentions.tolist()
    assert list(back.columns) == b.SCOPE_COLUMNS


def test_nsi_scored_scope_refuses_other_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    measure = tmp_path / "data/processed/direction-v1"
    measure.mkdir(parents=True)
    files, dictionary = tmp_path / "files.txt", tmp_path / "dict.csv"
    files.write_text("a\n")
    dictionary.write_text("dong,gu\n")
    b.write_scope(_scope().assign(polarity=1.0), measure / b.SCOPE_FILE)
    (measure / "summary.json").write_text(json.dumps(
        {"files_list_sha256": b.sha256(files), "dictionary_sha256": b.sha256(dictionary)}
    ))  # fmt: skip
    assert len(b.nsi_scored_scope(files, dictionary)) == len(_scope())
    files.write_text("b\n")
    with pytest.raises(ValueError):
        b.nsi_scored_scope(files, dictionary)


def test_run_stage_swaps_scored_scope(monkeypatch):
    import housing_workbench.study_v2_robustness as rb

    seen = {}
    monkeypatch.setattr(v2, "scored_scope", v2.scored_scope)
    monkeypatch.setattr(rb, "main", lambda argv: seen.setdefault("fn", v2.scored_scope) and 0)
    assert b.run_stage("study_v2_robustness", ["news"]) == 0
    assert seen["fn"] is b.nsi_scored_scope
    with pytest.raises(ValueError):
        b.run_stage("study_v2_more", [])


def test_workspace_points_direction_v1_at_measure(tmp_path):
    from housing_workbench.study_v2_excerpt import WORKSPACE_LINKS

    for item in WORKSPACE_LINKS:
        (tmp_path / item).mkdir(parents=True)
    measure = tmp_path / "data/processed/direction-nsi-nsi"
    measure.mkdir(parents=True)
    workspace = b.make_workspace("NSI", measure.relative_to(tmp_path), root=tmp_path)
    assert workspace == (tmp_path / "tmp/nsi-ws/NSI").resolve()
    assert (workspace / "data/processed/direction-v1").resolve() == measure.resolve()
    assert (workspace / "data/processed/study-v2").is_dir()
    with pytest.raises(ValueError):
        b.make_workspace("NSI", measure.relative_to(tmp_path), root=tmp_path)


def _table(complete):
    frame = pd.DataFrame({"gu_code": ["1", "1"], "month": ["2020-01", "2020-02"]})
    for column in b.NEWS_FREE[2:]:
        frame[column] = [1.0, np.nan]
    frame["complete"] = complete
    frame["used_seoul_fallback"] = [False, True]
    return frame


def test_table_check_requires_same_sample():
    assert b.table_check(_table([True, False]), _table([True, False]))["passed"]
    assert not b.table_check(_table([True, True]), _table([True, False]))["passed"]
    changed = _table([True, False])
    changed.loc[0, "ret_1m"] = 2.0
    assert not b.table_check(changed, _table([True, False]))["passed"]


def test_filter_contrast_is_nsi_minus_nsiu_error():
    months = pd.period_range("2020-01", periods=12, freq="M").astype(str)
    base = pd.DataFrame({"gu_code": "11110", "month": months, "y_true": 0.0, "model": "ridge",
                         "feature_group": "N", "horizon": 1})  # fmt: skip
    nsi = base.assign(y_pred=0.1)
    nsiu = base.assign(y_pred=0.3)
    out = b.filter_contrast(nsi, nsiu, "N", 1)
    assert out["nsi_minus_nsiu"] == pytest.approx(-0.2)
    assert out["mae_nsi"] == pytest.approx(0.1) and out["mae_nsiu"] == pytest.approx(0.3)


def test_own_set_reproduction_and_article_set_check(monkeypatch):
    labels = b.article_labels(_scores(), tau=0.8)
    corpus = pd.DataFrame({"article_id": list("abcde"), "month": ["2020-01"] * 3 + ["2020-02"] * 2})
    # NSI: 2020-01 relevant a(+1), b(-1); 2020-02 relevant d(-1), e(+1).
    monthly = pd.DataFrame({"month": ["2020-01", "2020-02"], "nsi_raw": [0.0, 0.0],
                            "nsi_n": [2, 2]})  # fmt: skip
    months = ["2020-01", "2020-02"]
    assert b.own_set_reproduction(labels, corpus, monthly, "NSI", months)["passed"]
    monthly.loc[0, "nsi_raw"] = 0.1
    assert not b.own_set_reproduction(labels, corpus, monthly, "NSI", months)["passed"]
    monkeypatch.setattr(b, "EXPECTED_DROPPED_MONTHS", ["2020-02"])
    scope = corpus.iloc[:4]
    assert b.article_set_check(scope, corpus, months)["passed"]
    shifted = scope.assign(month=["2020-01", "2020-01", "2020-02", "2020-02"])
    assert not b.article_set_check(shifted, corpus, months)["passed"]
    assert not b.article_set_check(corpus, corpus, months)["passed"]
