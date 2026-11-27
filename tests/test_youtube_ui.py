import json
from datetime import UTC, datetime, timedelta

from streamlit.testing.v1 import AppTest


def collection_app(path):
    code = (
        "from pathlib import Path\n"
        "from housing_workbench.ui import _render_youtube_collection\n"
        f"_render_youtube_collection(Path({str(path)!r}))\n"
    )
    return AppTest.from_string(code).run()


def test_collection_view_shows_operational_counts_without_comment_text(tmp_path):
    manifest = tmp_path / "manifest.json"
    now = datetime.now(UTC)
    manifest.write_text(
        json.dumps(
            {
                "videos": 2,
                "channels": 1,
                "collected_comments": 13,
                "start": "2020-01",
                "end": "2020-03",
                "collected_at": now.isoformat(),
                "delete_or_refresh_by": (now + timedelta(days=30)).isoformat(),
                "complete": True,
                "all_comments_complete": False,
                "rows": [{"text": "PRIVATE-COMMENT-CONTENT", "author": "PRIVATE-AUTHOR"}],
            }
        )
    )
    app = collection_app(manifest)
    assert not app.exception
    assert {m.label: m.value for m in app.metric} == {
        "수집 대상 영상": "2",
        "선택 채널": "1",
        "저장한 공개 댓글": "13",
    }
    text = " ".join(str(item.value) for item in app.markdown)
    assert "PRIVATE-COMMENT-CONTENT" not in text and "PRIVATE-AUTHOR" not in text
    assert "아직 계산하지 않았으며" in text


def test_expired_or_broken_collection_never_shows_fresh_counts(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(
        json.dumps(
            {
                "delete_or_refresh_by": (datetime.now(UTC) - timedelta(seconds=1)).isoformat(),
                "videos": 2,
                "channels": 1,
                "collected_comments": 13,
            }
        )
    )
    expired = collection_app(path)
    assert not expired.exception and not expired.metric
    assert any("기한이 지나" in message.value for message in expired.info)
    path.write_text("not-json")
    broken = collection_app(path)
    assert not broken.exception and not broken.metric
    assert any("확인할 수 없습니다" in message.value for message in broken.info)
