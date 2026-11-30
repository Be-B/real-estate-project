import numpy as np
import pandas as pd

from housing_workbench.direction_classifier import (
    baseline_accuracy,
    build_index,
    cross_validate,
    earliest_titles,
    fit,
    metrics,
    score,
    split_labeled,
)
from housing_workbench.llm_tone import _title_id

UP, DOWN, MID = "집값 상승 매수세 강세 급등", "집값 하락 거래 위축 약세 급락", "인사 행사 일정 발표"


def _titles(n_per=40):
    rows = []
    for k in range(n_per):
        month = f"{2014 + k * 8 // n_per}-{1 + k % 12:02d}"
        for text, label in ((UP, "낙관"), (DOWN, "비관"), (MID, "중립")):
            rows.append({"title": f"{text} {k}{label}", "month": month, "label": label})
    return pd.DataFrame(rows)


def test_earliest_titles_keeps_first_month():
    articles = pd.DataFrame({"title": ["a", "a", "b"], "month": ["2019-05", "2018-01", "2020-02"]})
    out = earliest_titles(articles).set_index("title").month
    assert out["a"] == "2018-01" and out["b"] == "2020-02"


def test_split_labeled_by_month():
    frame = pd.DataFrame({"title": ["a", "b", "c"], "month": ["2019-12", "2020-01", "2015-01"]})
    titles = earliest_titles(frame)
    labels = {_title_id("a"): "낙관", _title_id("b"): "비관"}
    train, holdout = split_labeled(titles, labels)
    assert list(train.title) == ["a"] and list(holdout.title) == ["b"]


def test_score_sign_and_cv():
    data = _titles()
    data["month"] = data.month.where(data.month <= "2019-12", "2019-12")
    train = data.sort_values("month", kind="stable").reset_index(drop=True)
    vec, model = fit(train.title, train.label, 1)
    polarity = score(vec, model, [UP + " 0낙관", DOWN + " 0비관"])
    assert polarity[0] > 0 > polarity[1]
    rows = cross_validate(train, grid=[1], folds=3)
    assert rows[0]["C"] == 1 and len(rows[0]["fold_macro_f1"]) == 3


def test_metrics_and_baseline():
    truth = ["낙관", "중립", "비관", "중립"]
    m = metrics(truth, truth)
    assert m["accuracy"] == 1.0 and m["cohen_kappa"] == 1.0
    assert baseline_accuracy(["중립", "중립", "낙관"], truth)["accuracy_with_train_majority"] == 0.5


def test_build_index_adds_seoul_tone():
    months = ["2020-01", "2020-02"]
    rows = [
        {
            "article_id": f"a{k}",
            "month": months[k % 2],
            "gu_mentions": ("송파구",) if k < 20 else (),
            "polarity": 0.5 if k % 2 else -0.5,
        }
        for k in range(30)
    ]
    index, stats = build_index(pd.DataFrame(rows), months)
    assert "seoul_tone" in index and np.isfinite(index.seoul_tone).all()
    assert stats["scored"] == 30
