import numpy as np
import pandas as pd
import pytest

from housing_workbench.direction_dl import (
    CLASSES,
    eval_steps,
    length_sorted_proba,
    lr_factor,
    polarity,
    predicted_labels,
    train_classifier,
    validation_split,
)


def test_validation_split_takes_ten_percent_of_2019_only():
    months = ["2018-05"] * 50 + ["2019-03"] * 100 + ["2019-11"] * 100
    train = pd.DataFrame({"title_id": [f"t{k}" for k in range(250)], "month": months})
    fit, valid = validation_split(train)
    assert len(valid) == 20 and valid.month.str.startswith("2019").all()
    assert len(fit) == 230 and set(fit.title_id).isdisjoint(valid.title_id)
    again = validation_split(train)[1]
    assert list(again.title_id) == list(valid.title_id)  # seed 42 is reproducible


def test_eval_steps_every_half_epoch():
    assert eval_steps(100) == [50, 100, 150, 200]
    assert eval_steps(5) == [3, 5, 8, 10]


def test_lr_factor_warmup_then_linear_decay():
    assert lr_factor(0, 10, 100) == 0.0
    assert lr_factor(5, 10, 100) == 0.5
    assert lr_factor(10, 10, 100) == 1.0
    assert lr_factor(55, 10, 100) == pytest.approx(0.5)
    assert lr_factor(100, 10, 100) == 0.0


def test_length_sorted_proba_restores_input_order():
    texts = ["ccc", "a", "bb", None]

    def predict(batch):
        return np.array([[len(t), 0.0, 1.0] for t in batch])

    out = length_sorted_proba(texts, predict, batch_size=2)
    assert out[:, 0].tolist() == [3, 1, 2, 0]


def test_polarity_and_labels_use_class_order():
    proba = np.array([[0.7, 0.2, 0.1], [0.1, 0.3, 0.6]])
    assert CLASSES == ["낙관", "중립", "비관"]
    assert np.allclose(polarity(proba), [0.6, -0.5])
    assert predicted_labels(proba).tolist() == ["낙관", "비관"]


def test_train_classifier_with_mock_model_keeps_best_checkpoint():
    torch = pytest.importorskip("torch")
    torch.set_num_threads(1)  # avoid an OpenMP clash with xgboost loaded by earlier tests
    vocab = {"상승": 1, "하락": 2, "발표": 3}

    class Output:
        def __init__(self, logits, loss):
            self.logits, self.loss = logits, loss

    class Mock(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.embed = torch.nn.EmbeddingBag(4, 3, mode="mean")

        def forward(self, input_ids, attention_mask, labels=None):
            logits = self.embed(input_ids)
            loss = None if labels is None else torch.nn.functional.cross_entropy(logits, labels)
            return Output(logits, loss)

    def encode(texts):
        ids = torch.tensor([[vocab.get(w, 0) for w in t.split()][:1] for t in texts])
        return {"input_ids": ids, "attention_mask": torch.ones_like(ids)}

    texts = ["상승 x", "하락 x", "발표 x"] * 20
    labels = ["낙관", "비관", "중립"] * 20
    saved = []
    result = train_classifier(
        texts,
        labels,
        texts[:9],
        labels[:9],
        model=Mock(),
        encode=encode,
        device="cpu",
        save=lambda model: saved.append(len(saved)),
        batch_size=8,
        learning_rate=0.5,
    )
    assert [row["step"] for row in result["history"]] == eval_steps(8)
    assert result["best_valid_macro_f1"] == max(r["valid_macro_f1"] for r in result["history"])
    assert len(saved) == sum(r["best_so_far"] for r in result["history"]) >= 1
    assert result["best_valid_macro_f1"] == 1.0
