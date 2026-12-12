import pandas as pd

from housing_workbench import youtube_channel_baseline as cb


def _channel(cid, n, up_share, hit_every, realized_up, start=0):
    rows = []
    for i in range(n):
        up = i < n * up_share
        realized = 0.05 if realized_up else -0.05
        hit = (realized > 0) == up if hit_every else False
        month = 1 + (i + start) % 12
        rows.append(
            {
                "channel_id": cid,
                "status": "scored",
                "direction": "상승" if up else "하락",
                "realized": realized,
                "hit": hit,
                "base_up": realized > 0,
                "base_momentum": i % 2 == 0,
                "m0": f"2020-{month:02d}",
            }
        )
    return rows


def test_paired_counts_and_fixed_direction():
    hit = pd.Series([True, True, False, False])
    base = pd.Series([True, False, True, False])
    assert cb.paired_counts(hit, base) == (1, 1)
    g = pd.DataFrame({"direction": ["하락", "하락", "상승"], "realized": [-0.1, 0.1, 0.2]})
    assert cb.fixed_direction_hit(g).tolist() == [True, False, False]


def test_rows_labels_stable_and_holm():
    frame = pd.DataFrame(
        _channel("a", 20, 1.0, True, True)
        + _channel("b", 12, 0.0, True, False)
        + _channel("c", 5, 1.0, True, True)
    )
    rows = cb.channel_rows(frame)
    assert [r["label"] for r in rows] == ["채널 A", "채널 B"]  # c has < 10 forecasts
    assert rows == cb.channel_rows(frame.sample(frac=1, random_state=1))
    a, b = rows
    assert a["always_up"]["diff"] == 0.0 and a["always_up"]["p_better"] == 1.0
    assert b["always_up"]["diff"] == 1.0 and b["share_up_calls"] == 0.0
    assert b["always_up"]["holm_p_better"] >= b["always_up"]["p_better"]
    assert b["fixed_direction"]["diff"] == 0.0
    assert cb.summary_counts(rows, "always_up")["ci_lower_above_0"] == 1
    assert "channel_id" not in str(cb.build(frame))


def _split_frame(second_hit_a):
    rows = []
    for cid, up_first in (("a", True), ("b", True)):
        for i in range(24):
            first = i < 12
            realized = 0.05 if i % 3 else -0.05
            hit = (realized > 0) if (cid == "a" or i % 2) else (realized < 0)
            if not first and cid == "a":
                hit = second_hit_a
            rows.append(
                {
                    "channel_id": cid,
                    "status": "scored",
                    "direction": "상승" if up_first else "하락",
                    "realized": realized,
                    "hit": hit,
                    "base_up": realized > 0,
                    "base_momentum": i % 2 == 0,
                    "m0": f"2020-{i + 1:02d}" if i < 12 else f"2021-{i - 11:02d}",
                }
            )
    return pd.DataFrame(rows)


def test_split_uses_dates_only_and_selection_ignores_second_half():
    f1, f2 = _split_frame(True), _split_frame(False)
    assert cb.split_months(f1) == cb.split_months(f2) == "2020-12"
    r1, r2 = cb.best_channel_split(f1), cb.best_channel_split(f2)
    assert r1["rows_first_half"] == 24 and r1["rows_second_half"] == 24
    assert r1["eligible_channels"] == 2
    assert r1["selected_by_rule"]["label"] == r2["selected_by_rule"]["label"]
    assert r1["selected_by_rule"]["first_half"] == r2["selected_by_rule"]["first_half"]
    assert "channel_id" not in str(r1)


def test_select_channels_ties_prefer_more_forecasts():
    first = {
        "x": {"_raw": (0.1, 0.8, 10), "n": 10},
        "y": {"_raw": (0.1, 0.7, 20), "n": 20},
    }
    assert cb.select_channels(first) == ("y", "x")
