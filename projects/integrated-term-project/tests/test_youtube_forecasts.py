import json

from housing_workbench import youtube_channels as yc
from housing_workbench import youtube_forecasts as yf


class _Response:
    def __init__(self, payload, status=200):
        self._payload, self.status_code = payload, status

    def json(self):
        return self._payload


SUBS = {"UCpred": "50000", "UCother": "500", "UCbig": "200000", "UCtalk": "30000"}


def _uploads(playlist, token):
    cid = "UC" + playlist[2:]
    if cid == "UCpred":
        if token is None:
            items = [
                (f"p{y}{k}", f"{y}-0{k + 1}-10T00:00:00Z", "내년 집값 폭락 전망")
                for y in range(2016, 2022)
                for k in range(2)
            ]
            return items, "next"
        return [("pold", "2014-05-01T00:00:00Z", "집값 전망")], "more"
    if cid == "UCtalk":
        items = [
            (f"t{y}{k}", f"{y}-03-0{k + 1}T00:00:00Z", f"집값 하락 온다ㅣ홍길동 {k + 1}부")
            for y in (2019, 2020, 2021, 2022)
            for k in range(3)
        ]
        return items, None
    return [(f"b{k}", "2020-01-01T00:00:00Z", "부동산 투자 강의") for k in range(12)], None


class FakeSession:
    """Answers the endpoints from tiny fixtures; quota error after `limit` searches."""

    def __init__(self, limit=None):
        self.calls, self.limit, self.searches = [], limit, 0

    def get(self, url, timeout, params):
        kind = url.rsplit("/", 1)[-1]
        self.calls.append((kind, dict(params)))
        if kind == "search" and params["type"] == "channel":
            return _Response(
                {
                    "items": [
                        {"snippet": {"channelId": c, "channelTitle": t}}
                        for c, t in (
                            ("UCbig", "부동산연구소"),
                            ("UCtalk", "집톡"),
                            ("UCn", "YTN 뉴스"),
                        )
                    ]
                }
            )
        if kind == "search":
            self.searches += 1
            if self.limit is not None and self.searches > self.limit:
                return _Response({"error": {"errors": [{"reason": "quotaExceeded"}]}}, 403)
            after = params["publishedAfter"]
            items = [
                {
                    "id": {"videoId": f"v{params['q'][:2]}{after[:7]}{n}"},
                    "snippet": {
                        "publishedAt": after.replace("T00:00:00Z", "T12:00:00Z")
                        if after.endswith("T00:00:00Z")
                        else after,
                        "channelId": "UCpred" if n < 2 else "UCother",
                        "channelTitle": "뉴스채널" if n == 2 else "부동산TV",
                        "title": "내년 집값 폭락 전망" if n < 2 else "인테리어 팁",
                    },
                }
                for n in range(3)
            ]
            return _Response({"items": items, "pageInfo": {"totalResults": 3}})
        if kind == "videos":
            ids = params["id"].split(",")
            return _Response(
                {
                    "items": [
                        {
                            "id": i,
                            "snippet": {
                                "publishedAt": "2020-03-01T00:00:00Z",
                                "channelId": "UCpred",
                                "channelTitle": "부동산TV",
                                "title": "집값 상승 예측",
                                "description": "d",
                                "tags": ["집값"],
                            },
                        }
                        for i in ids
                    ]
                }
            )
        if kind == "channels":
            return _Response(
                {
                    "items": [
                        {
                            "id": c,
                            "snippet": {
                                "title": {"UCbig": "부동산연구소", "UCtalk": "집톡"}.get(
                                    c, "부동산TV"
                                ),
                                "publishedAt": "2014-01-01T00:00:00Z",
                            },
                            "statistics": {
                                "subscriberCount": SUBS.get(c, "0"),
                                "videoCount": "100",
                                "viewCount": "1",
                            },
                            "contentDetails": {"relatedPlaylists": {"uploads": "UU" + c[2:]}},
                        }
                        for c in params["id"].split(",")
                    ]
                }
            )
        if kind == "playlistItems":
            items, nxt = _uploads(params["playlistId"], params.get("pageToken"))
            return _Response(
                {
                    "items": [
                        {
                            "snippet": {"title": t, "description": ""},
                            "contentDetails": {"videoId": v, "videoPublishedAt": d},
                        }
                        for v, d, t in items
                    ],
                    **({"nextPageToken": nxt} if nxt else {}),
                }
            )
        raise AssertionError(kind)


def test_halves_and_candidate_rule():
    assert len(yf.halves()) == 22
    assert yf.halves()[0][0] == "2015H1" and yf.halves()[-1][0] == "2025H2"
    assert yf.is_candidate("2024년 서울 아파트값 반등할까")
    assert not yf.is_candidate("인테리어 꿀팁")


def test_search_then_screen_then_final_details_and_key_never_written(tmp_path):
    root, log = tmp_path / "raw", tmp_path / "log.txt"
    session = FakeSession()
    first = yf.collect("SECRETKEY", root=root, session=session, sleep=lambda s: None, log_path=log)
    assert first["search"]["pages_expected"] == 88 and first["search"]["news_excluded"] > 0
    assert first["complete"] is False and first["channels_final"] == 0  # waits for §17.7
    out = yc.collect(
        "SECRETKEY", root=root, session=session, sleep=lambda s: None, log_path=tmp_path / "l.log"
    )
    funnel = out["funnel"]
    # UCother fails subscribers, UCn is news, UCbig has no candidates; UCpred and UCtalk pass
    assert funnel["subscribers_10k"] == 3 and funnel["candidates_10_years_2"] == 2
    screening = json.loads((root / "pool" / "screening.json").read_text())
    kinds = {e["channel_id"]: e["suggested_type"] for e in screening["eligible"]}
    assert kinds == {"UCpred": "1인 분석가", "UCtalk": "인터뷰·토크"}
    # uploads paging for UCpred stops at the page that reaches before 2015
    assert (
        sum(1 for k, p in session.calls if k == "playlistItems" and p["playlistId"] == "UUpred")
        == 3
    )
    final = yc.finalize(root)
    assert len(final["channels"]) == 2 and final["reviewed"] is False
    second = yf.collect("SECRETKEY", root=root, session=session, sleep=lambda s: None, log_path=log)
    assert second["channels_final"] == 2 and second["complete"] is True
    assert "pold" not in yf.upload_ids(root) and "p20160" in yf.upload_ids(
        root, candidates_only=True
    )
    for path in list(root.rglob("*.json")) + [
        log,
        tmp_path.parent / "tmp/logs/youtube_channels.log",
    ]:
        if path.exists():
            assert "SECRETKEY" not in path.read_text(encoding="utf-8")


def test_review_workbook_roundtrip(tmp_path):
    from openpyxl import load_workbook

    root = tmp_path / "raw"
    session = FakeSession()
    yf.collect("k", root=root, session=session, sleep=lambda s: None, log_path=tmp_path / "l")
    yc.collect("k", root=root, session=session, sleep=lambda s: None, log_path=tmp_path / "l.log")
    xlsx = yc.write_review(yc.screen(root), tmp_path / "review.xlsx")
    wb = load_workbook(xlsx)
    ws = wb["채널목록"]
    header = [c.value for c in ws[1]]
    for row in ws.iter_rows(min_row=2):
        if row[header.index("channel_id")].value == "UCtalk":
            row[header.index("포함(O/X)")].value = "X"
        else:
            row[header.index("유형(확정)")].value = "개인 투자자"
    wb.save(xlsx)
    final = yc.finalize(root, xlsx)
    assert [c["channel_id"] for c in final["channels"]] == ["UCpred"]
    assert final["channels"][0]["type"] == "개인 투자자" and final["type_changed"] == 1
    assert final["removed"] == {"review": 1}


def test_quota_stop_saves_progress_and_resumes(tmp_path):
    root = tmp_path / "raw"
    first = yf.collect(
        "k", root=root, session=FakeSession(limit=5), sleep=lambda s: None, log_path=tmp_path / "l"
    )
    assert first["stopped"]["reason"] == "quotaExceeded" and first["complete"] is False
    session = FakeSession()
    yf.collect("k", root=root, session=session, sleep=lambda s: None, log_path=tmp_path / "l")
    assert sum(1 for k, p in session.calls if k == "search") == 88 - 5


def test_prompt_blocks_and_label_parsing():
    from housing_workbench import youtube_forecast_labels as yl

    blocks = yl.prompt_blocks()
    assert "is_forecast" in blocks["system"] and blocks["schema"]["required"][0] == "is_forecast"
    item = {
        "published": "2023-05-02",
        "title": "내년 집값 반등",
        "tags": "없음",
        "description": "없음",
    }
    msg = yl.user_message(item, blocks["user"])
    assert "게시일: 2023-05-02" in msg and "{" not in msg
    params = yl.request_params(item, blocks)
    assert params["model"] == "claude-sonnet-5-5" and "부동산TV" not in json.dumps(params)
    ok = json.dumps({"is_forecast": True, "region": "서울", "district": None, "direction": "상승",
                     "horizon_months": 20, "magnitude_pct": None, "stance": "단정", "speaker": "홍길동"})  # fmt: skip
    assert yl.parse_label(ok)[1] is None
    no = json.dumps({"is_forecast": False, "region": "서울", "district": None, "direction": "상승",
                     "horizon_months": None, "magnitude_pct": None, "stance": None})  # fmt: skip
    label, err = yl.parse_label(no)
    assert err is None and label["direction"] is None
    bad = json.dumps({"is_forecast": True, "region": "부산", "district": None, "direction": "상승",
                      "horizon_months": None, "magnitude_pct": None, "stance": "단정"})  # fmt: skip
    assert yl.parse_label(bad)[1] == "region"


def _kb():
    from housing_workbench import youtube_forecast_score as ys

    months = [ys.month_add("2014-01", k) for k in range(155)]
    # Seoul rises until 2021-12, then falls; 강남구 always rises
    seoul = {}
    level = 100.0
    for m in months:
        level *= 1.01 if m <= "2021-12" else 0.99
        seoul[m] = level
    gangnam = {m: 100 * 1.005**k for k, m in enumerate(months)}
    outlook = {m: 110.0 for m in months}
    return {"서울": seoul, "강남구": gangnam}, outlook


def test_score_rows_rules():
    import pandas as pd

    from housing_workbench import youtube_forecast_score as ys

    index, outlook = _kb()
    base = {"channel_id": "c", "district": None, "magnitude_pct": None, "stance": "단정"}
    frame = pd.DataFrame([
        {**base, "video_id": "a", "published": "2021-03-10", "region": "서울", "direction": "하락", "horizon_months": None},
        {**base, "video_id": "b", "published": "2021-03-10", "region": "서울_구", "district": "강남",
         "direction": "상승", "horizon_months": 6},
        {**base, "video_id": "c", "published": "2026-01-05", "region": "서울", "direction": "상승", "horizon_months": 12},
        {**base, "video_id": "d", "published": "2020-01-05", "region": "기타지역", "direction": "상승", "horizon_months": 12},
        {**base, "video_id": "e", "published": "2020-01-05", "region": "서울", "direction": "보합", "horizon_months": 12},
    ])  # fmt: skip
    s = ys.score_rows(frame, index, outlook).set_index("video_id")
    assert s.loc["a", "h"] == 12 and not s.loc["a", "horizon_stated"]
    # 2021-03 -> 2022-03: 9 months up then 3 down -> net up, so the 하락 call misses
    assert (
        s.loc["a", "status"] == "scored" and not s.loc["a", "hit"] and s.loc["a", "base_momentum"]
    )
    assert s.loc["b", "kb_region"] == "강남구" and s.loc["b", "hit"]
    assert s.loc["c", "status"] == "not_yet_realized"
    assert s.loc["d", "status"] == "other_region" and s.loc["e", "status"] == "not_directional"


def test_stats_helpers():
    from housing_workbench import youtube_forecast_score as ys

    assert ys.month_add("2024-11", 3) == "2025-02" and ys.month_add("2024-01", -7) == "2023-06"
    assert ys.mcnemar_one_sided(5, 0) == 1 / 32
    assert ys.holm([0.01, 0.04, 0.03]) == [0.03, 0.06, 0.06]
    lo, hi = ys.wilson(8, 10)
    assert 0.49 < lo < 0.5 and 0.94 < hi < 0.95


def test_summary_channel_and_aggregate_run_on_synthetic_forecasts():
    import pandas as pd

    from housing_workbench import youtube_forecast_score as ys

    index, outlook = _kb()
    rows = []
    for k in range(60):
        month = ys.month_add("2016-01", k)
        for j in range(6):
            rows.append({"video_id": f"v{k}_{j}", "channel_id": "c1" if j < 3 else "c2", "published": month + "-15",
                         "region": "서울", "district": None, "direction": "하락" if j == 0 else "상승",
                         "horizon_months": 12, "magnitude_pct": 5.0 if j == 1 else None, "stance": "단정"})  # fmt: skip
    scored = ys.score_rows(pd.DataFrame(rows), index, outlook)
    summary = ys.summarize(scored)
    assert summary["scored"] == 360 and len(summary["vs_momentum"]["ci95"]) == 2
    channels = ys.channel_table(scored)
    assert [c["label"] for c in channels] == ["채널 A", "채널 B"] and all(
        "holm_p" in c for c in channels
    )
    assert ys.magnitude(scored)["n"] == 60
    assert ys.aggregate_signal(scored, index)["months"] == 60


def test_speaker_and_type_tables():
    import pandas as pd

    from housing_workbench import youtube_forecast_score as ys

    index, outlook = _kb()
    rows = []
    for k in range(24):
        month = ys.month_add("2017-01", k)
        for j, (cid, spk) in enumerate(
            (("talk", "홍 길동"), ("talk", "홍길동"), ("solo", None), ("other", None))
        ):
            rows.append({"video_id": f"x{k}{j}", "channel_id": cid, "published": month + "-02", "region": "서울",
                         "district": None, "direction": "상승", "horizon_months": 6, "magnitude_pct": None,
                         "stance": "단정", "speaker": spk})  # fmt: skip
    scored = ys.score_rows(pd.DataFrame(rows), index, outlook)
    final = {
        "talk": {"type": "인터뷰·토크", "tier": "1만–10만"},
        "solo": {"type": "1인 분석가", "tier": "50만 이상"},
    }
    channels = ys.channel_table(scored, final)
    assert {c["channel_id"] for c in channels} == {"talk", "solo"}  # unscreened channel left out
    speakers = ys.speaker_table(scored, final)
    assert len(speakers) == 1 and speakers[0]["n"] == 48 and speakers[0]["label"] == "출연자 1"
    assert set(ys.group_rates(scored, final, "type")) == {"인터뷰·토크", "1인 분석가"}


def test_transcripts_stop_on_first_block_and_resume(tmp_path):
    from housing_workbench import youtube_transcripts as yt

    class RequestBlocked(Exception):
        pass

    class NoTranscriptFound(Exception):
        pass

    def fetcher(vid):
        if vid == "none":
            raise NoTranscriptFound()
        if vid == "blocked":
            raise RequestBlocked()
        return {
            "language": "ko",
            "is_generated": True,
            "segments": [{"start": 0.0, "text": "내년 집값 하락"}],
        }

    sleeps = []
    out = yt.fetch_all(["a", "none", "blocked", "b"], tmp_path, fetcher=fetcher, sleep=sleeps.append,
                       log_path=tmp_path / "l")  # fmt: skip
    assert out["stopped"] == "RequestBlocked" and out["ok"] == 1 and out["none"] == 1
    assert sleeps == [yt.DELAY, yt.DELAY]  # paced, and no retry after the block
    assert not (yt.out_dir(tmp_path) / "b.json").exists()
    again = yt.fetch_all(
        ["a", "none", "b"], tmp_path, fetcher=fetcher, sleep=sleeps.append, log_path=tmp_path / "l"
    )
    assert again["skipped"] == 2 and again["ok"] == 1
    assert yt.load_transcripts(tmp_path)["a"]["chars"] == len("내년 집값 하락")


def test_watch_sample_is_fixed_and_refused_after_submit(tmp_path):
    import pandas as pd
    import pytest
    from openpyxl import load_workbook

    from housing_workbench import youtube_forecast_labels as yl

    items = pd.DataFrame({"video_id": [f"v{i:03d}" for i in range(150)], "published": "2020-01-01",
                          "title": "집값 전망"})  # fmt: skip
    a = yl.watch_sample(items)
    b = yl.watch_sample(items.sample(frac=1, random_state=1))
    assert len(a) == 100 and a["video_id"].tolist() == b["video_id"].tolist()
    out = tmp_path / "proc"
    first = yl.watch(tmp_path / "w.xlsx", items=items, out_dir=out)
    again = yl.watch(tmp_path / "w2.xlsx", items=items.iloc[::-1], out_dir=out)  # reuses the record
    assert first["sample"] == 100 and again["sample"] == 100
    ws = load_workbook(tmp_path / "w2.xlsx")["시청표"]
    assert ws.max_row == 101
    assert [ws.cell(i, 2).value for i in range(2, 102)] == a["video_id"].tolist()
    with pytest.raises(SystemExit):  # population changed after the draw: refuse, never redraw
        yl.watch(tmp_path / "w4.xlsx", items=items.head(50), out_dir=out)
    (out / "ledger.json").write_text("{}")
    with pytest.raises(SystemExit):
        yl.watch(tmp_path / "w3.xlsx", items=items, out_dir=out)


def test_watch_page_renders_without_ai_labels_and_validates_csv(tmp_path):
    import pandas as pd
    import pytest

    from housing_workbench import youtube_watch_page as wp

    sample = pd.DataFrame({"video_id": ["a1", "b2"], "published": ["2020-01-02", "2021-03-04"],
                           "title": ["집값 </script> 전망", "서울 하락"], "tags": ["없음", "x"],
                           "description": ["설명", "없음"]})  # fmt: skip
    page = wp.render(sample)
    assert (
        "</script> 전망" not in page
        and "is_forecast" in page
        and "AI 라벨" not in page.split("<script>")[1]
    )
    csv = tmp_path / "a.csv"
    csv.write_text("﻿video_id,is_forecast,region,direction,stance,watched,differs,memo\n"
                   'a1,O,서울,하락,단정,1,,"메모, 쉼표"\nb2,O,,,,,,\n', encoding="utf-8")  # fmt: skip
    frame = wp.read_answers(csv, ["a1", "b2"])
    assert frame["complete"].tolist() == [True, False]
    csv.write_text(
        "video_id,is_forecast,region,direction,stance,watched,differs,memo\na1,O,부산,하락,단정,,,\n"
    )
    with pytest.raises(ValueError):
        wp.read_answers(csv, ["a1"])


def test_missing_uploads_playlist_is_recorded_as_empty_not_a_crash():
    import pytest

    from housing_workbench.youtube import YouTubeError

    class Stub:
        def __init__(self, status):
            self.status = status

        def call(self, *a, **k):
            raise YouTubeError("x", status_code=self.status)

    page = yc._uploads_page(Stub(404), "UUx", None, "t")
    assert page == {"rows": [], "next_page_token": None, "error": "playlist_not_found"}
    with pytest.raises(YouTubeError):
        yc._uploads_page(Stub(400), "UUx", None, "t")


def test_parts_are_fixed_disjoint_and_capped(tmp_path, monkeypatch):
    import json

    import pandas as pd
    import pytest

    from housing_nsi import llm
    from housing_workbench import youtube_forecast_labels as yl

    items = pd.DataFrame({"video_id": [f"v{i:03d}" for i in range(25)], "channel_id": "c", "published": "2020-01-01",
                          "title": "집값 전망", "tags": "없음", "description": "없음",
                          "from_search": True, "screened_channel": False})  # fmt: skip
    parts = [yl.part_ids(items, k, 10) for k in (1, 2, 3)]
    assert [len(p) for p in parts] == [10, 10, 5] and len(set(sum(parts, []))) == 25
    assert yl.part_ids(items.iloc[::-1], 1, 10) == parts[0]
    monkeypatch.setattr(llm, "count_tokens", lambda api, params: 1000)
    made = []

    class Batch:
        id = "b1"

    def create(api, reqs):
        made.append([r["custom_id"] for r in reqs])
        return Batch()

    led = yl.submit(
        100, part=1, size=10, out_dir=tmp_path, items=items, api=object(), create=create
    )
    assert led["requests"] == 10 and set(made[0]) == set(parts[0])
    assert json.loads((tmp_path / "parts.json").read_text())["size"] == 10
    with pytest.raises(SystemExit):  # same part twice
        yl.submit(100, part=1, out_dir=tmp_path, items=items, api=object(), create=create)
    with pytest.raises(SystemExit):  # size is fixed after the first submit
        yl.submit(100, part=2, size=5, out_dir=tmp_path, items=items, api=object(), create=create)
    with pytest.raises(SystemExit):  # worst case over the cap
        yl.submit(0.0001, part=2, out_dir=tmp_path, items=items, api=object(), create=create)
    with pytest.raises(SystemExit):  # the watch sample can no longer be drawn
        yl.watch(tmp_path / "w.xlsx", items=items, out_dir=tmp_path)


def test_transcript_prompt_v3_and_excerpt_and_agreement():
    import pandas as pd

    from housing_workbench import youtube_forecast_labels as yl
    from housing_workbench import youtube_transcript_labels as tl

    v2, v3 = yl.prompt_blocks(), yl.prompt_blocks(tl.PROMPT)
    assert (
        v3["schema"] == v2["schema"] and "{transcript}" in v3["user"] and "결론부" in v3["system"]
    )
    assert "제목·태그·설명란" not in v3["system"]
    short = tl.excerpt([{"text": "가" * 10}, {"text": "나"}])
    assert short == "가" * 10 + " 나"
    long = tl.excerpt([{"text": "a" * 4000}, {"text": "b" * 4000}])
    assert long.startswith("a" * 3000) and long.endswith("b" * 2000) and "중략" in long
    item = {
        "video_id": "v1",
        "published": "2022-01-05",
        "title": "집값 전망",
        "transcript": "내린다",
    }
    req = tl._requests(pd.DataFrame([item]))[0]
    msg = req["params"]["messages"][0]["content"]
    assert "2022-01-05" in msg and "내린다" in msg and "{" not in msg
    agr = tl._agreement(
        pd.Series([True, True, False, False]), pd.Series([True, False, False, False])
    )
    assert agr["n"] == 4 and agr["agree"] == 0.75 and agr["a_yes"] == 2


def test_s400_draw_fixed_and_direction_only_rescore(tmp_path):
    import pandas as pd

    from housing_workbench import youtube_transcript_labels as tl

    scored = pd.DataFrame(
        {
            "video_id": [f"v{i:03d}" for i in range(500)] + ["x1"],
            "status": ["scored"] * 500 + ["other_region"],
        }
    )
    scored.to_parquet(tmp_path / "scored_private.parquet")
    ids = tl.draw_s400(tmp_path)
    assert len(ids) == 400 and len(set(ids)) == 400 and "x1" not in ids
    scored["status"] = "scored"
    scored.to_parquet(tmp_path / "scored_private.parquet")
    assert tl.draw_s400(tmp_path) == ids  # fixed once, never redrawn
    s = pd.DataFrame(
        {
            "video_id": ["a", "b", "c", "d", "e"],
            "status": ["scored"] * 5,
            "direction": ["하락", "하락", "상승", "상승", "하락"],
            "realized": [0.05, -0.02, 0.03, 0.01, 0.02],
            "hit": [False, True, True, True, False],
            "base_momentum": [True, False, True, True, True],
        }
    )
    tr = pd.DataFrame(
        {
            "video_id": ["a", "b", "c", "d", "e"],
            "type": ["succeeded"] * 5,
            "error": [None] * 5,
            "is_forecast": [True, True, True, False, True],
            "direction": ["상승", "하락", "상승", None, "보합"],
        }
    )
    out = tl.rescore_rows(s, tr, ["a", "b", "c", "d", "e"])
    assert out["rescored_n"] == 3 and out["dropped_not_forecast"] == 1
    assert out["dropped_flat_or_none"] == 1 and out["direction_same"] == 2
    assert out["headline_hit"]["hits"] == 2 and out["transcript_hit"]["hits"] == 3
    assert out["mcnemar_headline_vs_transcript"]["transcript_only"] == 1


def test_noncandidate_draw_fixed_and_report(tmp_path):
    import pandas as pd

    from housing_workbench import youtube_noncandidate as nc

    pd.DataFrame({"video_id": ["c1"]}).to_parquet(tmp_path / "items_private.parquet")
    rows = [{"video_id": f"v{i:04d}", "title": "오늘의 먹방"} for i in range(800)]
    rows += [{"video_id": "c1", "title": "뭐든"}, {"video_id": "k1", "title": "부동산 전망"}]
    ids = nc.draw(tmp_path, rows=rows)
    assert len(ids) == 500 and len(set(ids)) == 500 and not {"c1", "k1"} & set(ids)
    assert nc.draw(tmp_path, rows=rows[:600]) == ids  # fixed once
    labels = pd.DataFrame(
        {
            "type": ["succeeded"] * 4 + ["errored"],
            "error": [None] * 5,
            "is_forecast": [True, True, False, True, None],
            "direction": ["상승", "보합", None, "하락", None],
            "region": ["서울", "서울", None, "기타지역", None],
        }
    )
    out = nc.report_rows(labels, pool_n=1000)
    assert out["labelled"] == 4 and out["failed"] == 1
    assert out["forecast"]["k"] == 3 and out["scorable"]["k"] == 1
    assert out["scorable"]["pool_estimate"][1] == 250 and out["expand_rule_2pct_met"]


def test_noncandidate_parts_disjoint_and_exclude_sample():
    import pandas as pd

    from housing_workbench import youtube_noncandidate as nc

    frame = pd.DataFrame({"video_id": [f"v{i:05d}" for i in range(30000)]})
    sample = [f"v{i:05d}" for i in range(0, 1000, 2)]
    parts = [nc.part_ids(frame, sample, k) for k in (1, 2, 3)]
    assert [len(p) for p in parts] == [13000, 13000, 30000 - 500 - 26000]
    flat = [v for p in parts for v in p]
    assert len(set(flat)) == len(flat) == 29500 and not set(sample) & set(flat)
    assert nc.part_ids(frame, sample, 1) == parts[0]  # deterministic


def test_classifier_time_split_and_fit():
    import pandas as pd

    from housing_workbench import youtube_classifier as yc

    rows = []
    for year in (2019, 2020, 2021, 2022, 2023, 2024):
        for i in range(40):
            yes = i % 2 == 0
            rows.append({"video_id": f"{year}-{i}", "published": f"{year}-03-01",
                         "title": ("내년 집값 폭락 전망" if yes else "오늘의 요리 브이로그") + f" {i}",
                         "description": "없음", "is_forecast": yes})  # fmt: skip
    frame = yc.prepare(pd.DataFrame(rows))
    assert set(frame.loc[frame["year"] <= 2021, "split"]) == {"train"}
    assert set(frame.loc[frame["year"] == 2022, "split"]) == {"validation"}
    assert set(frame.loc[frame["year"] >= 2023, "split"]) == {"test"}
    assert frame["keyword"].iloc[0] and not frame["keyword"].iloc[1]
    out = yc.fit_task(frame, "is_forecast")
    assert out["test"]["f1"] == 1.0 and out["sizes"]["test"] == 80


def test_m10_draw_tops_up_each_month_to_ten():
    import pandas as pd

    from housing_workbench import youtube_transcript_labels as tl

    rows = []
    for month, n in (("2020-01", 15), ("2020-02", 4), ("2019-12", 30)):
        rows += [{"video_id": f"{month}-{i:02d}", "published": f"{month}-05", "is_forecast": True,
                  "direction": "하락", "region": "서울"} for i in range(n)]  # fmt: skip
    rows.append(
        {
            "video_id": "x",
            "published": "2020-01-09",
            "is_forecast": True,
            "direction": "보합",
            "region": "서울",
        }
    )
    labels = pd.DataFrame(rows)
    have = {"2020-01-00", "2020-01-01", "2020-01-02"}
    ids = tl.m10_draw_rows(labels, have, attempted=have | {"2020-01-03"})
    jan = [i for i in ids if i.startswith("2020-01")]
    assert len(jan) == 7 and "2020-01-03" not in jan and not set(jan) & have
    assert len([i for i in ids if i.startswith("2020-02")]) == 4
    assert not [i for i in ids if i.startswith("2019")] and "x" not in ids
    assert ids == tl.m10_draw_rows(labels, have, attempted=have | {"2020-01-03"})
