import json

import pytest

from housing_workbench.artifacts import demo_bundle, load_bundle
from housing_workbench.cli import main


def test_source_status_does_not_output_secrets(monkeypatch, capsys):
    monkeypatch.setenv("DATA_GO_KR_SERVICE_KEY", "PRIVATE-TEST-KEY")
    assert main(["sources", "--json"]) == 0
    output = capsys.readouterr().out
    assert "설정됨" in output
    assert "PRIVATE-TEST-KEY" not in output
    assert len(json.loads(output)) >= 5


def test_import_panel_round_trip_and_refuse_overwrite(tmp_path, capsys):
    csv = tmp_path / "input.csv"
    demo_bundle().panel.to_csv(csv, index=False)
    target = tmp_path / "bundle"
    args = [
        "import-panel",
        "--csv",
        str(csv),
        "--source",
        "테스트 합성값",
        "--run-id",
        "test-import",
        "--output",
        str(target),
        "--demo",
    ]
    assert main(args) == 0
    bundle = load_bundle(target)
    assert bundle.manifest["is_demo"] is True
    assert bundle.manifest["run_id"] == "test-import"
    assert len(bundle.panel) == 1200
    assert main(args) == 1
    assert "이미 있습니다" in capsys.readouterr().err
    with (target / "district_month.csv").open("a") as file:
        file.write("\n")
    with pytest.raises(ValueError, match="checksum"):
        load_bundle(target)


def test_corpus_cli_passes_private_key_without_printing_it(monkeypatch, tmp_path, capsys):
    import housing_workbench.youtube_corpus as corpus

    calls = []

    def collect(key, **options):
        calls.append((key, options))
        return {"complete": True, "videos": 2, "channels": 1, "collected_comments": 13}

    monkeypatch.setenv("YOUTUBE_API_KEY", "PRIVATE-YOUTUBE-KEY")
    monkeypatch.setattr(corpus, "collect_corpus", collect)
    output = tmp_path / "corpus"
    assert (
        main(["collect-youtube", "--start", "2020-01", "--end", "2020-03", "--output", str(output)])
        == 0
    )
    assert calls[0][0] == "PRIVATE-YOUTUBE-KEY"
    assert calls[0][1]["output"] == output
    assert calls[0][1]["comment_pages"] == 2
    assert "PRIVATE-YOUTUBE-KEY" not in capsys.readouterr().out


def test_youtube_purge_cli_is_a_dry_run_until_apply(monkeypatch, tmp_path):
    import housing_workbench.youtube_corpus as corpus

    modes = []

    def purge(output, *, dry_run):
        modes.append(dry_run)
        assert output == tmp_path
        return []

    monkeypatch.setattr(corpus, "purge_expired", purge)
    assert main(["purge-youtube", "--output", str(tmp_path)]) == 0
    assert main(["purge-youtube", "--output", str(tmp_path), "--apply"]) == 0
    assert modes == [True, False]
