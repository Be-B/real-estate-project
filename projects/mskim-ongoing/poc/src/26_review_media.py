"""23번 자료의 대출 언급 격차를 같은 월, 텍스트 범위, 발행처 가중치로 재계산한다."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

import numpy as np
import pandas as pd


POC = Path(__file__).resolve().parents[1]
YT = POC / "data/datasets/youtube_news_price"
NEWS = POC / "data/datasets/news_price"
OUT = POC / "out/media_review"
TOPICS = runpy.run_path(str(POC / "src/23_youtube_summaries.py"))["TOPICS"]


def mentions(text, topic):
    return text.str.contains(TOPICS[topic], case=False, regex=True, na=False)


def documents(frame, publisher, supplement):
    docs = frame[["ym", "title", publisher]].rename(columns={publisher: "publisher"}).copy()
    text = docs.title + " " + frame[supplement]
    docs["full"] = mentions(text, "loan")
    docs["first_200"] = mentions(text.str.slice(stop=200), "loan")
    docs["title_only"] = mentions(docs.title, "loan")
    docs["housing_title"] = mentions(docs.title, "housing")
    docs["seoul_housing_title"] = docs.housing_title & docs.title.str.contains("서울", regex=False)
    docs["title_chars"] = docs.title.str.len()
    docs["full_chars"] = text.str.len()
    return docs


def monthly_rates(docs, field):
    by_month = docs.groupby("ym")
    out = by_month.agg(docs=("title", "size"), hits=(field, "sum"), publishers=("publisher", "nunique"),
                       median_title_chars=("title_chars", "median"), median_full_chars=("full_chars", "median"))
    out["doc_rate"] = out.hits / out.docs
    out["publisher_rate"] = docs.groupby(["ym", "publisher"])[field].mean().groupby("ym").mean()
    return out


def compare(month_cells, windows):
    records = []
    for (candidates, field), group in month_cells.groupby(["candidates", "field"], sort=False):
        for window, allowed in windows.items():
            pair = group.loc[group.ym.isin(allowed)]
            if pair.empty:
                continue
            for weighting in ("pooled_docs", "equal_months", "equal_months_and_publishers"):
                row = dict(candidates=candidates, field=field, window=window, weighting=weighting,
                           months=len(pair))
                for source in ("yt", "news"):
                    hits = pair[f"{source}_hits"].sum()
                    count = pair[f"{source}_docs"].sum()
                    row[f"{source}_hits"] = hits
                    row[f"{source}_docs"] = count
                    if weighting == "pooled_docs":
                        rate = hits / count
                    else:
                        unit = "publisher_rate" if weighting == "equal_months_and_publishers" else "doc_rate"
                        rate = pair[f"{source}_{unit}"].mean()
                    row[f"{source}_pct"] = 100 * rate
                row["gap_pp"] = row["yt_pct"] - row["news_pct"]
                records.append(row)
    return pd.DataFrame(records)


def check_local_archive(root, sources, videos, test_months):
    stamps = []
    for row in sources.itertuples():
        path = root / row.source_path
        if hashlib.sha256(path.read_bytes()).hexdigest() != row.sha256:
            raise ValueError(f"자료셋 버전과 다른 로컬 파일: {row.source_path}")
        stat = path.stat()
        birth = getattr(stat, "st_birthtime", None)
        stamps.append(dict(video_id=row.video_id, used=row.used, source_path=row.source_path, sha256=row.sha256,
                           local_birth_kst=pd.Timestamp.fromtimestamp(birth, tz="Asia/Seoul") if birth is not None else pd.NaT,
                           local_modified_kst=pd.Timestamp.fromtimestamp(stat.st_mtime, tz="Asia/Seoul")))
    times = pd.DataFrame(stamps).merge(videos[["video_id", "published", "ym", "housing"]], on="video_id",
                                      validate="many_to_one")
    times["common_test_housing"] = times.used & times.housing & times.ym.isin(test_months)
    times["days_to_local_modification"] = (times.local_modified_kst.dt.tz_localize(None).dt.normalize()
                                           - times.published).dt.days.astype("Int64")
    times.to_csv(OUT / "local_summary_times.csv", index=False)


def main(source_root=None):
    videos = pd.read_parquet(YT / "videos.parquet")
    sources = pd.read_parquet(YT / "source_summaries.parquet")
    manifest = pd.read_csv(YT / "manifest.csv")
    pd.testing.assert_frame_equal(sources[manifest.columns], manifest, check_dtype=False)
    hashes = sources.summary_markdown.map(lambda text: hashlib.sha256(text.encode("utf-8")).hexdigest())
    assert hashes.eq(sources.sha256).all()
    chosen = sources.loc[sources.used].set_index("video_id").sort_index()
    assert videos.video_id.is_unique and chosen.index.is_unique
    pd.testing.assert_frame_equal(videos.set_index("video_id").sort_index()[chosen.columns.drop("used")],
                                  chosen.drop(columns="used"))
    articles = pd.read_parquet(NEWS / "articles.parquet")
    assert articles.id.is_unique
    reference = pd.read_csv(YT / "news_video_month.csv").set_index("ym")
    news_month = pd.read_csv(NEWS / "monthly_news.csv").set_index("ym")
    panel = pd.read_parquet(NEWS / "district_month.parquet")
    joined = pd.read_parquet(YT / "news_video_price_panel.parquet")
    targets = ["y1", "y3", "y6", "y12"]
    panel_keys = ["ym", "gu"]
    assert not joined.duplicated(panel_keys).any()
    pd.testing.assert_frame_equal(panel.set_index(panel_keys).sort_index(),
                                  joined[panel.columns].set_index(panel_keys).sort_index())

    yt = documents(videos, "channel", "short_summary")
    news = documents(articles, "provider", "excerpt")
    assert mentions(videos.title + " " + videos.short_summary, "housing").eq(videos.housing).all()
    assert yt.full.eq(videos.loan).all()
    yt_base = yt.loc[videos.housing & yt.ym.notna()]
    news_base = news.loc[articles.rule_relevant]
    base_months = pd.Index(sorted(set(yt_base.ym) & set(news_base.ym)))
    test = panel.loc[panel.common_test]
    test_months = pd.Index(test.ym.unique()).intersection(base_months)
    sample_months = {"sep_2026": ["2026-09"], "all_paired": base_months, "common_test": test_months}

    selections = [
        ("original", yt_base, news_base, ("full", "first_200", "title_only")),
        ("housing_title", yt.loc[yt.housing_title], news.loc[news.housing_title], ("title_only",)),
        ("seoul_housing_title", yt.loc[yt.seoul_housing_title], news.loc[news.seoul_housing_title], ("title_only",)),
    ]
    monthly = []
    for candidates, left, right, fields in selections:
        for field in fields:
            y = monthly_rates(left, field).add_prefix("yt_")
            n = monthly_rates(right, field).add_prefix("news_")
            pairs = y.join(n, how="inner").loc[lambda df: df.index.isin(base_months)]
            monthly.append(pairs.reset_index().assign(candidates=candidates, field=field))
    cells = pd.concat(monthly, ignore_index=True)
    comparisons = compare(cells, sample_months)
    original = cells.loc[cells.candidates.eq("original") & cells.field.eq("full")].set_index("ym")
    for source in ("yt", "news"):
        np.testing.assert_allclose(original[f"{source}_doc_rate"], reference.loc[original.index, f"{source}_loan_share"])
    np.testing.assert_array_equal(original.yt_docs, reference.loc[original.index, "yt_housing"])
    np.testing.assert_array_equal(original.news_docs, news_month.loc[original.index, "n"])

    y6 = test.groupby("ym").y6.mean()
    np.testing.assert_allclose(y6, reference.loc[y6.index, "avg_y6"])
    correlations = []
    overlap = []
    for minimum in (1, 3):
        months = test_months.intersection(original.index[original.yt_docs.ge(minimum)])
        v = yt_base.loc[yt_base.ym.isin(months)]
        overlap.append(dict(min_videos=minimum, months=len(months), district_months=int(test.ym.isin(months).sum()),
                            videos=len(v), one_channel_months=int(v.groupby("ym").publisher.nunique().eq(1).sum()),
                            top_two_channels=v.publisher.value_counts().head(2).to_dict()))
        for field in ("full", "title_only"):
            frame = cells.loc[cells.candidates.eq("original") & cells.field.eq(field)].set_index("ym").loc[months]
            for unit in ("doc_rate", "publisher_rate"):
                for source in ("yt", "news"):
                    rho = frame[f"{source}_{unit}"].corr(y6.loc[months], method="spearman")
                    correlations.append(dict(min_videos=minimum, months=len(months), field=field, weighting=unit,
                                             source=source, h=6, rho=rho))
    correlations = pd.DataFrame(correlations)
    keys = ["min_videos", "source"]
    r23 = pd.read_csv(YT / "loan_price_descriptive.csv").query("h == 6").set_index(keys).sort_index()
    reproduced = correlations.query("field == 'full' and weighting == 'doc_rate'").set_index(keys).sort_index()
    pd.testing.assert_index_equal(reproduced.index, r23.index)
    np.testing.assert_allclose(reproduced.rho, r23.rho)
    np.testing.assert_array_equal(reproduced.months, r23.n_months)

    # Header is a secondary publication-date record and may copy the metadata.
    header = videos.summary_markdown.str.slice(stop=2500).str.extract(
        r"^(?:[-* ]*)\**(?:업로드(?:\s*날짜|일|\s*일자)?|게시일)\**\s*[:：]\s*\**(\d{4}-\d{2}-\d{2})",
        flags=re.M, expand=False)
    meta = videos.date_source.eq("meta")
    dated = videos.ym.dropna()
    days = news_month.loc[base_months, "sampled_days"]
    audit = dict(
        source_files=len(sources), verified_hashes=int(hashes.eq(sources.sha256).sum()), unique_videos=len(videos),
        all_channels=int(videos.channel.nunique()), top_all_channels=videos.channel.value_counts().head(2).to_dict(),
        duplicate_ids=sources.loc[sources.video_id.duplicated(), "video_id"].tolist(),
        date_sources=videos.date_source.value_counts().to_dict(), metadata_and_header_agree=int(
            header.loc[meta].eq(videos.loc[meta, "published"].dt.strftime("%Y-%m-%d")).sum()),
        first_month=dated.min(), last_month=dated.max(), calendar_months=len(pd.period_range(dated.min(), dated.max(), freq="M")),
        months_any_video=int(dated.nunique()), housing_candidates=int(videos.housing.sum()), dated_housing=len(yt_base),
        months_housing=len(base_months), single_channel_months=int(original.yt_publishers.eq(1).sum()),
        one_video_months=int(original.yt_docs.eq(1).sum()), housing_2026=int(yt_base.ym.str.startswith("2026").sum()),
        housing_jul_oct_2026=int(yt_base.ym.between("2026-07", "2026-10").sum()),
        top_dated_housing_channels=yt_base.publisher.value_counts().head(2).to_dict(),
        deduplicated_news=len(articles), news_candidates=len(news_base), paired_news=int(original.news_docs.sum()),
        raw_news_sample_days_min_median_max=[int(days.min()), float(days.median()), int(days.max())],
        sep_sampled_news_days=int(days.loc["2026-09"]), price_panel_rows=len(panel),
        price_panel_months_any_video=int(joined.loc[joined.yt_observed.eq(True), "ym"].nunique()),
        price_panel_months_housing=int(joined.loc[joined.yt_housing.gt(0), "ym"].nunique()),
        common_test_months=int(test.ym.nunique()), common_test_district_months=len(test), overlap=overlap,
    )
    OUT.mkdir(parents=True, exist_ok=True)
    cells.to_csv(OUT / "monthly.csv", index=False)
    comparisons.to_csv(OUT / "comparisons.csv", index=False)
    correlations.to_csv(OUT / "price_sensitivity.csv", index=False)
    (OUT / "coverage.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if source_root is not None:
        check_local_archive(source_root, sources, videos, test_months)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, help="23번 원본 요약 디렉터리. 지정하면 해시와 로컬 파일 시각도 검증")
    main(parser.parse_args().source_root)
