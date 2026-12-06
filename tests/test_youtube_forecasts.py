import json

from housing_workbench import youtube_forecasts as yf


class _Response:
    def __init__(self, payload, status=200):
        self._payload, self.status_code = payload, status

    def json(self):
        return self._payload


class FakeSession:
    """Answers the four endpoints from tiny fixtures; quota error after `limit` searches."""

    def __init__(self, limit=None):
        self.calls, self.limit, self.searches = [], limit, 0

    def get(self, url, timeout, params):
        kind = url.rsplit("/", 1)[-1]
        self.calls.append((kind, dict(params)))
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
            return _Response({"items": [
                {"id": i, "snippet": {"publishedAt": "2020-03-01T00:00:00Z", "channelId": "UCpred",
                                      "channelTitle": "부동산TV", "title": "집값 상승 예측", "description": "d",
                                      "tags": ["집값"]}} for i in ids]})  # fmt: skip
        if kind == "channels":
            return _Response(
                {
                    "items": [
                        {
                            "id": "UCpred",
                            "contentDetails": {"relatedPlaylists": {"uploads": "UUpred"}},
                        }
                    ]
                }
            )
        if kind == "playlistItems":
            return _Response({"items": [
                {"contentDetails": {"videoId": "up1", "videoPublishedAt": "2021-05-01T00:00:00Z"}},
                {"contentDetails": {"videoId": "up2", "videoPublishedAt": "2014-05-01T00:00:00Z"}},
            ], "nextPageToken": "next"})  # fmt: skip
        raise AssertionError(kind)


def test_halves_and_candidate_rule():
    assert len(yf.halves()) == 22
    assert yf.halves()[0][0] == "2015H1" and yf.halves()[-1][0] == "2025H2"
    assert yf.is_candidate("2024년 서울 아파트값 반등할까")
    assert not yf.is_candidate("인테리어 꿀팁")


def test_collect_end_to_end_and_key_never_written(tmp_path):
    session = FakeSession()
    log = tmp_path / "log.txt"
    manifest = yf.collect("SECRETKEY", root=tmp_path / "raw", session=session,
                          sleep=lambda s: None, log_path=log)  # fmt: skip
    assert manifest["search"]["pages_expected"] == 88
    assert manifest["search"]["news_excluded"] > 0
    assert manifest["channels_selected"] == 1
    # uploads paging stops once a page reaches before 2015; only the in-window upload is kept
    assert sum(1 for k, _ in session.calls if k == "playlistItems") == 1
    assert "up1" in yf.upload_ids(tmp_path / "raw") and "up2" not in yf.upload_ids(tmp_path / "raw")
    assert manifest["complete"] is True
    for path in list((tmp_path / "raw").rglob("*.json")) + [log]:
        assert "SECRETKEY" not in path.read_text(encoding="utf-8")


def test_quota_stop_saves_progress_and_resumes(tmp_path):
    root = tmp_path / "raw"
    first = yf.collect("k", root=root, session=FakeSession(limit=5), sleep=lambda s: None,
                       log_path=tmp_path / "l")  # fmt: skip
    assert first["stopped"]["reason"] == "quotaExceeded" and first["complete"] is False
    session = FakeSession()
    second = yf.collect(
        "k", root=root, session=session, sleep=lambda s: None, log_path=tmp_path / "l"
    )
    assert sum(1 for k, _ in session.calls if k == "search") == 88 - 5
    assert second["complete"] is True
    assert json.loads((root / "manifest.json").read_text())["complete"] is True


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
                     "horizon_months": 20, "magnitude_pct": None, "stance": "단정"})  # fmt: skip
    assert yl.parse_label(ok)[1] is None
    no = json.dumps({"is_forecast": False, "region": "서울", "district": None, "direction": "상승",
                     "horizon_months": None, "magnitude_pct": None, "stance": None})  # fmt: skip
    label, err = yl.parse_label(no)
    assert err is None and label["direction"] is None
    bad = json.dumps({"is_forecast": True, "region": "부산", "district": None, "direction": "상승",
                      "horizon_months": None, "magnitude_pct": None, "stance": "단정"})  # fmt: skip
    assert yl.parse_label(bad)[1] == "region"
