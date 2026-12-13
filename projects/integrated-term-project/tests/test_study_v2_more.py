import numpy as np
import pandas as pd
import pytest

from housing_workbench import study_v2_more as more


def test_item_groups_single_and_drop_one():
    groups = more.item_groups()
    f, s = groups["F+"], groups["S+"]
    for key, column in more.ITEMS.items():
        assert groups[f"F+{key}"] == [*f, column]
        assert column not in groups[f"S+-{key}"]
        assert len(groups[f"S+-{key}"]) == len(s) - 1
        assert set(groups[f"S+-{key}"]) | {column} == set(s)


def test_centered_ma_and_turning_points():
    months = pd.period_range("2020-01", periods=20, freq="M").astype(str)
    values = pd.Series([1.0] * 10 + [-1.0] * 10, index=months)
    ma = more.centered_ma(values)
    assert ma.iloc[:3].isna().all() and ma.iloc[-3:].isna().all()
    assert ma.iloc[5] == pytest.approx(1.0)
    # index 9 averages months 6..12: four +1 (first weighted 0.5) and three −1 (last 0.5)
    assert ma.iloc[9] == pytest.approx((0.5 + 1 + 1 + 1 - 1 - 1 - 0.5) / 6)
    assert more.turning_points(ma) == [months[10]]


def test_in_turning_window_uses_target_end_month():
    flags = more.in_turning_window(["2021-12", "2022-01", "2022-07", "2022-08"], ["2022-07"])
    # target ends: 2022-03 (4 before), 2022-04 (3 before), 2022-10 (+3), 2022-11 (+4)
    assert flags.tolist() == [False, True, True, False]
    assert not more.in_turning_window(["2020-01"], []).any()


def _frame(seed=0, months=40):
    rng = np.random.default_rng(seed)
    calendar = pd.period_range("2020-01", periods=months, freq="M").astype(str)
    rows = []
    for gu in ("11110", "11140", "11170"):
        for month in calendar:
            truth = rng.normal(0.2, 1.0)
            for name, noise in (("S+", 0.2), ("F+", 0.8), ("G0", 0.9), ("ARIMA", 1.2),
                                ("gu_mean", 1.5)):  # fmt: skip
                for horizon in (1, 3):
                    rows.append(
                        {"gu_code": gu, "gu": gu, "month": month, "horizon": horizon,
                         "y_true": truth, "y_pred": truth + rng.normal(0, noise),
                         "model": "cmp", "feature_group": name}
                    )  # fmt: skip
    return pd.DataFrame(rows)


def test_direction_test_favors_accurate_model_and_window_ratio():
    frame = _frame()
    overall = more.direction_test(frame, "S+", "ARIMA")
    assert overall["hit_rate_b"] > overall["hit_rate_a"]
    assert overall["diff_loss_b_minus_a"] < 0
    assert overall["dm_one_sided_p"] < 0.05
    assert overall["ci_95"][1] < 0
    months = sorted(frame.month.unique())[5:20]
    windowed = more.direction_test(frame, "S+", "ARIMA", months)
    assert windowed["months_in_scope"] == 15
    side = frame.loc[frame.horizon.eq(3) & frame.month.isin(months)]
    loss = lambda g: more.zero_one_loss(side.loc[side.feature_group.eq(g)]).to_numpy()  # noqa: E731
    assert windowed["diff_loss_b_minus_a"] == pytest.approx(
        loss("S+").mean() - loss("ARIMA").mean()
    )
    lo, hi = windowed["ci_95"]
    assert lo <= windowed["diff_loss_b_minus_a"] <= hi


def test_ratio_bootstrap_needs_five_blocks():
    assert more.ratio_block_bootstrap(np.ones(12), np.ones(12), block=3) is None
    ci = more.ratio_block_bootstrap(np.arange(30.0), np.ones(30), block=3)
    assert ci[0] < 14.5 < ci[1]


def test_mcnemar_counts():
    out = more.mcnemar(np.array([0, 0, 1, 0, 1]), np.array([1, 1, 0, 0, 1]))
    assert out["b_right_a_wrong"] == 2 and out["a_right_b_wrong"] == 1


def test_add_combinations_is_equal_weight_mean():
    frame = _frame()
    combined = more.add_combinations(frame)
    key = ["gu_code", "month", "horizon"]
    pick = lambda g: combined.loc[combined.feature_group.eq(g)].set_index(key).y_pred  # noqa: E731
    assert np.allclose(pick("C1"), ((pick("S+") + pick("ARIMA")) / 2).loc[pick("C1").index])
    c2 = (pick("S+") + pick("F+") + pick("ARIMA")) / 3
    assert np.allclose(pick("C2c"), c2.loc[pick("C2c").index])
    tests = more.analyze_combine({"main": frame})["main"]["tests"]
    assert tests["H7b"]["diff_b_minus_a"] < 0
    assert "holm_p" in tests["H7a"] and "holm_p" not in tests["H7c"]


def test_extend_panel_carries_rate_and_blanks_trades():
    panel = pd.DataFrame(
        {"gu_code": ["11110", "11110"], "month": ["2026-09", "2026-10"],
         "trade_cnt": [10.0, 9.0], "base_rate": [3.0, 3.25]}
    )  # fmt: skip
    out, months = more.extend_panel(panel, "2026-12")
    assert months == ["2026-11", "2026-12"]
    tail = out.loc[out.month.isin(months)]
    assert tail.base_rate.eq(3.25).all() and tail.trade_cnt.isna().all()
    assert more.extend_panel(panel, "2026-10")[1] == []


def _kb(months, values):
    return pd.DataFrame(
        {"level": "gu", "gu_code": "11110", "month": months, "apt_sale_index": values}
    )


def test_score_prospective_scores_published_and_refuses_pending():
    forecasts = pd.DataFrame(
        {"origin_month": "2026-11", "horizon": [1, 3], "target_month": ["2026-12", "2027-02"],
         "gu_code": "11110", "gu": "종로구", "model": "S+", "forecast_pct": [0.5, 1.0]}
    )  # fmt: skip
    with pytest.raises(ValueError, match="공표되지 않은"):
        more.score_prospective(forecasts, _kb(["2026-10", "2026-11"], [100.0, 101.0]))
    out = more.score_prospective(forecasts, _kb(["2026-11", "2026-12"], [100.0, 101.0]))
    truth = 100 * np.log(1.01)
    assert out["scored"]["h1"]["models"]["S+"]["mae_pp"] == pytest.approx(abs(0.5 - truth))
    assert out["pending"] == [{"horizon": 3, "target_month": "2027-02"}]


def _scored_titles(n=30):
    rng = np.random.default_rng(1)
    classes = np.array(["낙관", "중립", "비관"])
    return pd.DataFrame(
        {"title_id": [f"t{i:03d}" for i in range(n)], "title": [f"제목 {i}" for i in range(n)],
         "month": "2021-01", "predicted": classes[rng.integers(0, 3, n)]}
    )  # fmt: skip


def test_stratified_sample_sizes_ids_and_determinism():
    titles = _scored_titles(90)
    per = {"낙관": 4, "중립": 4, "비관": 3}
    a = more.stratified_sample(titles, per, seed=42)
    b = more.stratified_sample(titles, per, seed=42)
    assert a.equals(b)
    assert a.stratum.value_counts().to_dict() == per
    assert (a.stratum == a.predicted).all()
    assert a.id.tolist() == [f"L{i:03d}" for i in range(1, 12)]
    with pytest.raises(ValueError):
        more.stratified_sample(titles, {"낙관": 1000}, seed=42)


def _key_and_labels():
    key = pd.DataFrame(
        {"id": ["L001", "L002", "L003", "L004"], "predicted": ["낙관", "비관", "중립", "낙관"],
         "stratum": ["낙관", "비관", "중립", "낙관"], "stratum_population": [50, 30, 20, 50]}
    )  # fmt: skip
    labels = pd.DataFrame(
        {"id": key.id, "label_1": ["상승", "하락", "상승", "상승"], "label_2": None,
         "adjudicated": None}
    )  # fmt: skip
    return key, labels


def test_score_labels_refuses_empty_and_partial():
    key, labels = _key_and_labels()
    with pytest.raises(ValueError, match="모두 비어"):
        more.score_labels(labels.assign(label_1=None), key)
    with pytest.raises(ValueError, match="비어 있는 행이 1개"):
        more.score_labels(labels.assign(label_1=["상승", None, "중립", "상승"]), key)
    with pytest.raises(ValueError, match="라벨_2가 1/4"):
        more.score_labels(labels.assign(label_2=["상승", None, None, None]), key)
    with pytest.raises(ValueError, match="허용되지 않는"):
        more.score_labels(labels.assign(label_1=["낙관", "하락", "중립", "상승"]), key)


def test_score_labels_one_and_two_annotators():
    key, labels = _key_and_labels()
    one = more.score_labels(labels, key)
    assert one["annotators"] == 1 and one["inter_annotator"] is None
    assert one["vs_label_1"]["accuracy"] == pytest.approx(0.75)
    # strata: 낙관 2/2, 비관 1/1, 중립 0/1; population shares 50/100, 30/100, 20/100
    assert one["vs_label_1"]["accuracy_population_weighted"] == pytest.approx(0.8)
    two = more.score_labels(labels.assign(label_2=["상승", "하락", "중립", "하락"]), key)
    assert two["annotators"] == 2
    assert two["inter_annotator"]["percent_agreement"] == pytest.approx(0.5)
    assert two["adjudication"]["covered"] == 2 and not two["adjudication"]["complete"]
    assert two["vs_adjudicated"]["n"] == 2
    full = more.score_labels(
        labels.assign(
            label_2=["상승", "하락", "중립", "하락"], adjudicated=[None, None, "중립", "상승"]
        ),
        key,
    )
    assert full["adjudication"]["complete"] and full["vs_adjudicated"]["accuracy"] == 1.0


def test_workbook_round_trip(tmp_path):
    pytest.importorskip("openpyxl")
    from openpyxl import load_workbook

    sample = more.stratified_sample(_scored_titles(60), {"낙관": 2, "중립": 2, "비관": 2})
    path = tmp_path / "kit.xlsx"
    more.write_workbook(sample, path)
    book = load_workbook(path)
    sheet = book["라벨링"]
    assert [c.value for c in sheet[1]] == more.XLSX_COLUMNS
    assert sheet.freeze_panes == "A2"
    assert sheet.data_validations.dataValidation[0].formula1 == '"상승,하락,중립"'
    assert "stratum" not in [c.value for c in sheet[1]] and "predicted" not in str(sheet[1])
    assert book["안내"]["A1"].value == more.GUIDE[0]
    with pytest.raises(ValueError):
        more.score_labels(more.read_labels(path), sample.assign(stratum_population=10))
    sheet["D2"] = "상승"
    for row in range(2, 8):
        sheet[f"D{row}"] = "중립"
    book.save(path)
    labels = more.read_labels(path)
    assert labels.label_1.eq("중립").all() and labels.label_2.isna().all()
    result = more.score_labels(labels, sample.assign(stratum_population=10))
    assert result["annotators"] == 1 and result["n"] == 6


def test_read_labels_csv(tmp_path):
    path = tmp_path / "sheet.csv"
    pd.DataFrame(
        {"id": ["L001", "L002"], "month": "2021-01", "title": "x", "annotator_1": ["상승", " "],
         "annotator_2": "", "adjudicated": "", "memo": ""}
    ).to_csv(path, index=False, encoding="utf-8-sig")  # fmt: skip
    labels = more.read_labels(path)
    assert labels.label_1.tolist() == ["상승", None]
    assert labels.label_2.isna().all()


def test_labeler_parsing_and_wording():
    assert more.parse_labeler("human") == "human"
    assert more.parse_labeler("ai:claude-opus-5-5") == "ai:claude-opus-5-5"
    for bad in ("", "ai:", "AI:Claude", "opus", "ai:claude opus"):
        with pytest.raises(ValueError):
            more.parse_labeler(bad)
    ai = more.labeler_fields("ai:claude-opus-5-5")
    assert ai["basis"] == "AI(claude-opus-5-5) 기준" and ai["labeler_kind"] == "ai"
    assert "사람" not in ai["metric_wording"] and not ai["human_validation"]
    assert more.labeler_fields("human")["basis"] == "사람 기준"
    base = more.LABEL_SCORES
    assert more.label_scores_path(base, "human") == base
    assert more.label_scores_path(base, "ai:claude-opus-5-5").name == (
        "more_label_scores_ai-claude-opus-5-5.json"
    )


def _parts(tmp_path, rows_per_part):
    paths = []
    for k, rows in enumerate(rows_per_part, start=1):
        path = tmp_path / f"opus_part{k}.csv"
        pd.DataFrame(rows, columns=["id", "label", "memo"]).to_csv(path, index=False)
        paths.append(path)
    return paths


def test_read_ai_parts_validates_ids_and_values(tmp_path):
    ids = {"L001", "L002", "L003"}
    good = _parts(
        tmp_path, [[("L001", "상승", ""), ("L002", " 하락 ", "x")], [("L003", "중립", "")]]
    )
    merged = more.read_ai_parts(good, ids)
    assert merged.label.tolist() == ["상승", "하락", "중립"]
    with pytest.raises(ValueError, match="빠진 id 1개"):
        more.read_ai_parts(good[:1], ids)
    dup = _parts(tmp_path, [[("L001", "상승", ""), ("L001", "상승", ""), ("L002", "하락", "")],
                            [("L003", "중립", "")]])  # fmt: skip
    with pytest.raises(ValueError, match="중복 id"):
        more.read_ai_parts(dup, ids)
    bad = _parts(tmp_path, [[("L001", "낙관", ""), ("L002", "", ""), ("L003", "중립", "")]])
    with pytest.raises(ValueError, match="허용되지 않는 라벨 2개"):
        more.read_ai_parts(bad, ids)


def test_ai_workbook_copy_is_marked_and_scoring_checks_labeler(tmp_path):
    pytest.importorskip("openpyxl")
    from openpyxl import load_workbook

    sample = more.stratified_sample(_scored_titles(60), {"낙관": 2, "중립": 2, "비관": 2})
    original = tmp_path / "kit.xlsx"
    more.write_workbook(sample, original)
    before = original.read_bytes()
    labels = pd.DataFrame({"id": sample.id, "label": "중립", "memo": "m"})
    with pytest.raises(ValueError, match="AI라벨"):
        more.write_ai_workbook(
            original, labels, original, "ai:claude-opus-5-5", {"라벨_1": "label"}, "메모"
        )
    with pytest.raises(ValueError, match="AI라벨"):
        more.write_ai_workbook(original, labels, tmp_path / "copy.xlsx", "ai:claude-opus-5-5",
                               {"라벨_1": "label"}, "메모")  # fmt: skip
    with pytest.raises(ValueError, match="ai:"):
        more.write_ai_workbook(original, labels, tmp_path / "kit_AI라벨-opus.xlsx", "human",
                               {"라벨_1": "label"}, "메모")  # fmt: skip
    copy = tmp_path / "kit_AI라벨-opus.xlsx"
    more.write_ai_workbook(
        original, labels, copy, "ai:claude-opus-5-5", {"라벨_1": "label"}, "메모"
    )
    assert original.read_bytes() == before
    assert more.sheet_labeler(original) == "human"
    assert more.sheet_labeler(copy) == "ai:claude-opus-5-5"
    assert load_workbook(copy).sheetnames[0] == more.LABELER_SHEET
    more.check_sheet_labeler(copy, "ai:claude-opus-5-5")
    with pytest.raises(ValueError, match="라벨러는 ai:claude-opus-5-5"):
        more.check_sheet_labeler(copy, "human")
    with pytest.raises(ValueError, match="라벨러는 human"):
        more.check_sheet_labeler(original, "ai:claude-opus-5-5")
    read = more.read_labels(copy)
    assert read.label_1.eq("중립").all() and read.label_2.isna().all()
    with pytest.raises(ValueError, match="이미 라벨"):
        more.write_ai_workbook(copy, labels, tmp_path / "again_AI라벨.xlsx", "ai:claude-opus-5-5",
                               {"라벨_1": "label"}, "메모")  # fmt: skip


def test_label_score_cli_requires_labeler():
    with pytest.raises(SystemExit):
        more.main(["label-score"])


def test_bootstrap_scores_and_compare_models():
    key = pd.DataFrame({"stratum": ["낙관"] * 4 + ["비관"] * 4,
                        "stratum_population": [75] * 4 + [25] * 4})  # fmt: skip
    truth = pd.Series(["낙관"] * 4 + ["비관"] * 4)
    perfect = more.bootstrap_scores(truth, truth, key, repetitions=50)
    assert perfect["accuracy"] == [1.0, 1.0] and perfect["accuracy_population_weighted"] == [
        1.0,
        1.0,
    ]
    first = pd.Series(["낙관", "낙관", "중립", "중립", "비관", "비관", "비관", "비관"])
    second = truth
    a = more.bootstrap_scores(truth, first, key, repetitions=200, seed=42)
    b = more.bootstrap_scores(truth, first, key, repetitions=200, seed=42)
    assert a == b and a["accuracy"][0] <= 0.75 <= a["accuracy"][1]
    cmp = more.compare_models(truth, first, second, key, repetitions=200)
    assert cmp["only_D_correct"] == 2 and cmp["only_T_correct"] == 0
    assert cmp["accuracy_diff_D_minus_T"] == pytest.approx(0.25)
    # weighted: T = 0.75*0.5 + 0.25*1 = 0.625, D = 1
    assert cmp["weighted_accuracy_diff_D_minus_T"] == pytest.approx(0.375)
    assert cmp["mcnemar_exact_p"] == pytest.approx(0.5)


def test_check_table_skips_appended_months():
    columns = [*more.v2.GROUPS["SN"], "target_1", "target_3"]
    base = pd.DataFrame({"gu_code": "11110", "month": ["2026-10", "2026-11"]})
    stored = base.assign(**{c: [1.0, np.nan] for c in columns})
    rebuilt = base.assign(**{c: [1.0, 2.0] for c in columns})
    assert more.check_table(rebuilt, stored, ["2026-11"]) == 1
    with pytest.raises(ValueError):
        more.check_table(rebuilt, stored)


def test_extend_sample_excludes_existing_and_continues_ids():
    titles = _scored_titles(150)
    first = more.stratified_sample(titles, {"낙관": 5, "중립": 5, "비관": 5}, seed=42)
    per = {"낙관": 4, "중립": 3, "비관": 3}
    ext = more.extend_sample(titles, first.title_id, per, seed=43, first_id=16)
    again = more.extend_sample(titles, first.title_id, per, seed=43, first_id=16)
    assert ext.equals(again)
    assert not set(ext.title_id) & set(first.title_id)
    assert ext.stratum.value_counts().to_dict() == per and (ext.stratum == ext.predicted).all()
    assert ext.id.tolist() == [f"L{i:03d}" for i in range(16, 26)]
    # population sizes are the full population, the same as the first kit's key
    full = titles.predicted.value_counts()
    assert (ext.stratum_population == ext.stratum.map(full)).all()
    assert (first.stratum_population == first.stratum.map(full)).all()
    # same draw rule as stratified_sample on the remaining titles (only ids/population rewritten)
    rest = titles.loc[~titles.title_id.isin(first.title_id)]
    plain = more.stratified_sample(rest, per, seed=43)
    assert plain.title_id.tolist() == ext.title_id.tolist()


def test_read_keys_concatenates_and_refuses_inconsistent(tmp_path):
    a = pd.DataFrame({"id": ["L001", "L002"], "title_id": ["a", "b"], "stratum": ["낙관", "비관"],
                      "stratum_population": [50, 30], "predicted": ["낙관", "비관"]})  # fmt: skip
    b = pd.DataFrame({"id": ["L201"], "title_id": ["c"], "stratum": ["낙관"],
                      "stratum_population": [50], "predicted": ["낙관"]})  # fmt: skip
    pa, pb = tmp_path / "a.csv", tmp_path / "b.csv"
    a.to_csv(pa, index=False)
    b.to_csv(pb, index=False)
    assert more.read_keys([pa, pb]).id.tolist() == ["L001", "L002", "L201"]
    b.assign(stratum_population=51).to_csv(pb, index=False)
    with pytest.raises(ValueError, match="모집단"):
        more.read_keys([pa, pb])
    b.assign(id="L001").to_csv(pb, index=False)
    with pytest.raises(ValueError, match="겹칩니다"):
        more.read_keys([pa, pb])


def test_label_score_combines_files_and_writes_to_out(tmp_path):
    pytest.importorskip("openpyxl")
    from openpyxl import load_workbook

    titles = _scored_titles(150)
    first = more.stratified_sample(titles, {"낙관": 3, "중립": 3, "비관": 2}, seed=42)
    ext = more.extend_sample(titles, first.title_id, {"낙관": 2, "중립": 1, "비관": 1}, 43, 9)
    paths = {}
    for name, sample in (("first", first), ("ext", ext)):
        key = tmp_path / f"{name}_key.csv"
        sample[["id", "title_id", "month", "stratum", "stratum_population", "predicted"]].to_csv(
            key, index=False
        )
        second = "상승" if name == "first" else "하락"  # agree on the first file only
        for column, label in (("D", "상승"), ("E", second)):
            path = tmp_path / f"{name}_{column}.xlsx"
            more.write_workbook(sample, path)
            book = load_workbook(path)
            for row in range(2, len(sample) + 2):
                book["라벨링"][f"{column}{row}"] = label
            book.save(path)
            paths[name, column] = path
        paths[name] = key
    out = tmp_path / "combined.json"
    code = more.main(["label-score", "--labeler", "human",
                      "--sheet", str(paths["first", "D"]), str(paths["ext", "D"]),
                      "--sheet2", str(paths["first", "E"]), str(paths["ext", "E"]),
                      "--key", str(paths["first"]), str(paths["ext"]), "--out", str(out)])  # fmt: skip
    assert code == 0
    import json

    result = json.loads(out.read_text(encoding="utf-8"))
    assert result["n"] == 12 and result["annotators"] == 2
    strata = result["vs_label_1"]["by_predicted_class"]
    assert {k: v["n"] for k, v in strata.items()} == {"낙관": 5, "중립": 4, "비관": 3}
    assert result["inter_annotator"]["disagreements"] == 4
    assert result["adjudication"]["covered"] == 8


def test_simple_random_sample_excludes_and_is_deterministic():
    titles = _scored_titles(200)
    exclude = titles.title_id.iloc[:50]
    a = more.simple_random_sample(titles, exclude, 30, seed=47)
    assert a.equals(more.simple_random_sample(titles, exclude, 30, seed=47))
    assert not set(a.title_id) & set(exclude) and a.title_id.is_unique
    assert a.id.tolist() == [f"R{i:03d}" for i in range(1, 31)]
    assert not a.equals(more.simple_random_sample(titles, exclude, 30, seed=48))
    with pytest.raises(ValueError):
        more.simple_random_sample(titles, exclude, 151, seed=47)
