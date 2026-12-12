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
