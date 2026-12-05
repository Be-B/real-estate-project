import numpy as np
import pandas as pd
import pytest

from housing_nsi import classify


def test_time_targets_and_decode_roundtrip():
    labels = ["현재", "미래", "현재+미래"]
    t = classify.time_targets(labels)
    np.testing.assert_array_equal(t, [[1, 0], [0, 1], [1, 1]])
    assert list(classify.decode_time(t[:, 0], t[:, 1])) == labels
    # neither output ≥ 0.5 → 현재 (protocol §4 ④)
    assert list(classify.decode_time([0.2], [0.4])) == ["현재"]
    with pytest.raises(ValueError):
        classify.time_targets(["과거"])


def test_choose_tau_prefers_recall_then_f1_and_falls_back():
    y = np.array([1, 1, 1, 1, 0, 0, 0, 0, 0, 0])
    p = np.array([0.95, 0.85, 0.75, 0.35, 0.65, 0.25, 0.15, 0.05, 0.05, 0.05])
    out = classify.choose_tau(y, p)
    # τ ≤ 0.3 keeps recall 1.0; τ=0.3 has the best F1 among them (precision 4/6).
    assert out["tau"] == 0.3 and out["rule"].startswith("recall")
    out = classify.choose_tau(y, p, grid=(0.8, 0.9))
    assert out["tau"] == 0.8 and out["rule"].startswith("no tau")


def test_metrics_and_weights():
    m = classify.binary_metrics([1, 1, 0, 0], [1, 0, 0, 1])
    assert m["recall"] == 0.5 and m["precision"] == 0.5 and m["accuracy"] == 0.5
    w = classify.binary_metrics([1, 0], [1, 1], weights=[3, 1])
    assert w["accuracy"] == pytest.approx(0.75)
    mc = classify.multiclass_metrics(["긍정", "부정", "중립"], ["긍정", "중립", "중립"],
                                     ("긍정", "중립", "부정"))  # fmt: skip
    assert mc["accuracy"] == pytest.approx(2 / 3)
    assert mc["per_class"]["부정"]["f1"] == 0
    tm = classify.time_metrics(["현재", "미래"], ["현재+미래", "미래"])
    assert tm["hamming_loss"] == pytest.approx(0.25) and tm["exact_accuracy"] == 0.5


def test_stratum_weights_scale_to_population():
    strata = pd.Series(["ad", "ad", "other"])
    w = classify.stratum_weights(strata, {"oot/ad": 10, "oot/other": 90}, "oot")
    np.testing.assert_allclose(w, [5, 5, 90])


def test_paired_bootstrap_detects_better_predictor():
    y = np.array(["긍정", "부정", "중립"] * 30, dtype=object)
    good = y.copy()
    bad = np.array(["중립"] * 90, dtype=object)
    f1 = lambda t, p: classify.multiclass_metrics(t, p, ("긍정", "중립", "부정"))["macro_f1"]  # noqa: E731
    out = classify.paired_bootstrap_diff(f1, y, good, bad, n=200)
    assert out["diff"] > 0 and out["ci95"][0] > 0


def test_eval_steps_half_epochs():
    assert classify.eval_steps(10, epochs=2) == [5, 10, 15, 20]


def test_losses_match_definitions():
    torch = pytest.importorskip("torch")
    logits = torch.tensor([[2.0, 0.0, -1.0], [0.0, 0.0, 0.0]])
    y = torch.tensor([0, 2])
    logp = torch.log_softmax(logits, -1)
    nll = -logp[torch.arange(2), y]
    ce = classify.loss_fn("ce", 0, "sentiment")(logits, y)
    assert torch.isclose(ce, nll.mean())
    # MiLe with γ=0 is cross-entropy; γ=1 scales by (1 + entropy)
    assert torch.isclose(classify.loss_fn("mile", 0, "sentiment")(logits, y), nll.mean())
    entropy = -(logp.exp() * logp).sum(-1)
    mile = classify.loss_fn("mile", 1, "sentiment")(logits, y)
    assert torch.isclose(mile, ((1 + entropy) * nll).mean())
    focal = classify.loss_fn("focal", 2, "sentiment")(logits, y)
    p_t = torch.exp(-nll)
    assert torch.isclose(focal, ((1 - p_t) ** 2 * nll).mean())
    w = classify.class_weights(np.array([0, 0, 0, 1, 2, 2]), 3)
    np.testing.assert_allclose(w, [6 / 9, 2, 1])
    weighted = classify.loss_fn("weighted", 0, "sentiment", w)(logits, y)
    assert torch.isclose(
        weighted, (nll * torch.tensor([w[0], w[2]], dtype=torch.float32)).sum() / float(w[0] + w[2])
    )
    # binary (time): uniform prediction has entropy log 2
    zero = torch.zeros(1, 2)
    target = torch.tensor([[1.0, 0.0]])
    b = classify.loss_fn("mile", 1, "time")(zero, target)
    assert torch.isclose(b, torch.tensor((1 + np.log(2)) * np.log(2), dtype=torch.float32))
