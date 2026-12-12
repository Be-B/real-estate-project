"""후향적 전망 대조. 프로젝트 루트에서 poc/.venv/bin/python poc/src/39_forecast_claim_audit.py 실행."""

from pathlib import Path

import numpy as np
import pandas as pd

POC = Path(__file__).resolve().parents[1]
DATA = POC / "data/datasets/forecast_claims"
OUT = POC / "out/forecast_claims"
HORIZONS = (1, 3, 6, 12)
HOUSE = r"집값|아파트\s*(?:값|가격)|주택\s*가격|부동산\s*(?:시장|전망|대전망)|하반기\s*부동산"
FUTURE = r"전망|예측|오를|떨어질|오른다|내린다|상승할|하락할|떨어집니다|어떻게\s*될|이렇게\s*됩|이어질|오를까|내릴까|떨어질까"


def screen_titles():
    inputs = (
        ("video", "youtube_news_price/videos.parquet", "video_id"),
        ("news", "news_price/articles.parquet", "id"),
    )
    result = []
    for media, path, key in inputs:
        docs = pd.read_parquet(POC / "data/datasets" / path, columns=[key, "ym", "title"])
        period = docs.ym.between("2025-06", "2026-09")
        mask = docs.title.str.contains(HOUSE, na=False) & docs.title.str.contains(FUTURE, na=False)
        selected = docs.loc[period & mask].rename(columns={key: "id"}).assign(media=media)
        result.append(selected)
    return pd.concat(result).sort_values(["media", "ym", "id"])


def screen_flow(candidates):
    counts = []
    for media, group in candidates.groupby("media"):
        review = pd.read_csv(DATA / f"{media}_screen.csv", dtype=str)
        assert set(review.id) == set(group.id)
        for decision, rows in review.groupby("decision"):
            counts.append(dict(media=media, candidate_documents=group.id.nunique(), decision=decision,
                               reviewed_rows=len(rows), documents_with_decision=rows.id.nunique()))
    return pd.DataFrame(counts)


def grade_annual():
    forecasts = pd.read_csv(DATA / "ledger.csv", dtype={"year": "Int64"})
    supplement = pd.read_csv(DATA / "historical_supplement.csv", dtype={"year": "Int64"})
    # 같은 신문 설문을 별도의 보충 수집에서도 찾았다.
    forecasts = pd.concat([forecasts, supplement]).drop_duplicates("id")
    annual = pd.read_csv(DATA / "official_annual.csv")
    assert forecasts.id.is_unique and annual.year.is_unique
    annual["official_sign"] = np.sign(annual.return_pct)
    direct = forecasts.kind.isin(["survey", "direct", "briefing", "survey_response"])
    # VM24는 문답 편집자가 2025년을 명시한 추세 사례. 엄격한 쌍에는 들어가지 않는다.
    graded = forecasts.loc[direct | forecasts.id.eq("VM24")].copy()
    assert graded.scope.eq("서울 아파트 매매").all()
    assert pd.to_datetime(graded.published).dt.year.lt(graded.year).all()
    graded = graded.merge(annual, on="year", validate="many_to_one")
    graded["matches_official"] = graded.sign.eq(graded.official_sign)
    graded["always_up_matches"] = graded.official_sign.eq(1)
    # '추세'는 연말 방향으로 해석한 사례로만 제시한다.
    graded["literal"] = graded.kind.ne("trend")
    graded["origin_month"] = graded.published.str[:7]
    strict = graded.loc[graded.literal]
    keys = ["origin_month", "scope", "year"]
    cols = keys + ["id", "event", "kind", "sign", "matches_official"]
    pairs = strict.loc[strict.format.eq("video"), cols].merge(
        strict.loc[strict.format.eq("news"), cols], on=keys, suffixes=("_video", "_news"))
    # 설문 후기·재배포는 같은 시장에 관해 독립적으로 취재한 두 매체의 한 쌍이 아니다.
    independent = pairs.loc[pairs.event_video.ne(pairs.event_news)]
    within = pairs.loc[pairs.event_video.eq(pairs.event_news) & pairs.kind_video.eq("survey_response")].copy()
    within = within.merge(pd.read_csv(DATA / "survey_counts.csv"), left_on="event_news", right_on="event",
                          validate="many_to_one")
    for sign, name in [(1, "up"), (0, "flat"), (-1, "down")]:
        within[f"others_{name}"] = within[name] - within.sign_video.eq(sign).astype(int)
    return graded, independent, within


def annual_price_sensitivity(years):
    trades = pd.read_parquet(POC / "data/proc/trades_clean.parquet", columns=["ym", "gu", "ppm2"])
    rows = []
    for year in sorted(set(years)):
        base, end = f"{year - 1}-12", f"{year}-12"
        subset = trades[trades.ym.isin([base, end])]
        levels = subset.groupby(["gu", "ym"]).ppm2.median().unstack()
        returns = levels[end] / levels[base] - 1
        assert len(returns) == 25 and returns.notna().all()
        pooled = subset.groupby("ym").ppm2.median()
        rows.append(dict(year=year, gu_n=len(returns), gu_up=int((returns > 0).sum()),
                         mean_gu_pct=100 * returns.mean(), base_pooled_ppm2=pooled[base],
                         end_pooled_ppm2=pooled[end], pooled_pct=100 * (pooled[end] / pooled[base] - 1)))
    return pd.DataFrame(rows)


def monthly_rate_changes():
    dates = pd.read_csv(POC / "data/raw/rate/bok_base_rate_changes.csv", parse_dates=["date"])
    levels = dates.set_index("date").base_rate.sort_index().resample("ME").last().ffill()
    changes = levels.diff()
    changes.index = changes.index.to_period("M").astype(str)
    return changes.rename("change_pp")


def rate_rule():
    panel = pd.read_parquet(POC / "out/direction/panel.parquet")
    records = panel.loc[panel.common_test].copy()
    cols = [f"y{h}" for h in HORIZONS]
    assert not records.duplicated(["gu", "ym"]).any()
    assert records.groupby("ym").size().le(25).all() and records[cols].notna().all().all()
    monthly = records.groupby("ym")[cols].mean().join(monthly_rate_changes())
    monthly["gu_n"] = records.groupby("ym").size()
    assert monthly.change_pp.notna().all()
    monthly["rate_event"] = np.select([monthly.change_pp.gt(0), monthly.change_pp.lt(0)],
                                     ["인상", "인하"], default="동결")
    out = []
    for event, group in [("전체", monthly), *monthly.groupby("rate_event")]:
        for h in HORIZONS:
            returns = group[f"y{h}"]
            out.append(dict(rate_event=event, months=len(group), horizon=h, down=int((returns < 0).sum()),
                            up=int((returns > 0).sum()), flat=int((returns == 0).sum())))
    return monthly.reset_index(), pd.DataFrame(out)


def earlier_hikes():
    trades = pd.read_parquet(POC / "data/proc/trades_clean.parquet", columns=["ym", "gu", "ppm2"])
    groups = trades.groupby(["ym", "gu"]).ppm2.agg(["median", "size"])
    prices = groups["median"].where(groups["size"].ge(5)).unstack()
    changes = monthly_rate_changes().loc["2008-03":"2017-12"]
    rows = []
    for origin in changes[changes.gt(0)].index:
        dates = [str(pd.Period(origin, freq="M") + h) for h in HORIZONS]
        sample = prices.loc[[origin, *dates]].dropna(axis=1)
        returns = 100 * (sample.iloc[1:] / sample.iloc[0] - 1).mean(axis=1)
        rows.append(dict(origin=origin, gu_n=sample.shape[1], **dict(zip(["m1", "m3", "m6", "m12"], returns))))
    return pd.DataFrame(rows)


def listings_rule():
    snapshots = pd.read_csv(DATA / "jeonse_listings.csv").sort_values("ym")
    panel = pd.read_parquet(POC / "out/direction/panel.parquet").set_index(["ym", "gu"]).sort_index()
    # 발표 자료에 건수가 명시된 네 시점만 사용한다. 사이의 월은 보간하지 않는다.
    rows = []
    for previous, current in zip(snapshots.itertuples(), snapshots.iloc[1:].itertuples()):
        for h in HORIZONS:
            target = str(pd.Period(current.ym, freq="M") + h)
            returns = panel.loc[current.ym, f"y{h}"].dropna()
            rows.append(dict(prior_month=previous.ym, origin=current.ym, horizon=h, target=target,
                             listings=current.listings, delta_listings_pct=100*(current.listings/previous.listings-1),
                             gu_n=len(returns), mean_gu_return_pct=returns.mean()))
    return pd.DataFrame(rows)


def check_spoken_rate_window(months):
    panel = pd.read_parquet(POC / "out/direction/panel.parquet")
    prices = panel.pivot(index="ym", columns="gu", values="price")
    claim = pd.read_csv(DATA / "ledger.csv").set_index("id").loc["KIM22"]
    changes = pd.read_csv(POC / "data/raw/rate/bok_base_rate_changes.csv", parse_dates=["date"])
    later_hikes = changes[changes.base_rate.diff().gt(0) & changes.date.gt(pd.Timestamp(claim.published))]
    origins = set(later_hikes.date.dt.strftime("%Y-%m"))
    rows = []
    for origin in months.loc[months.ym.isin(origins) & months.rate_event.eq("인상"), "ym"]:
        eligible = panel.loc[panel.ym.eq(origin) & panel.common_test, "gu"]
        dates = [str(pd.Period(origin, freq="M") + h) for h in range(3, 7)]
        sample = prices.loc[[origin, *dates], eligible].dropna(axis=1)
        returns = 100 * (sample.iloc[1:] / sample.iloc[0] - 1).mean(axis=1)
        rows.append(dict(origin=origin, gu_n=sample.shape[1], **dict(zip(["m3", "m4", "m5", "m6"], returns)),
                         any_down=bool(returns.lt(0).any()), all_down=bool(returns.lt(0).all())))
    return pd.DataFrame(rows)


def plot_rate_window(windows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

    family = next((name for name in ("Apple SD Gothic Neo", "Noto Sans CJK KR", "Malgun Gothic")
                   if name in font_manager.get_font_names()), "sans-serif")
    values = windows[["m3", "m4", "m5", "m6"]].to_numpy()
    span = max(abs(values.min()), abs(values.max()))
    colors = LinearSegmentedColormap.from_list("returns", ["#76bcb2", "#faf9f4", "#dfa478"])
    with plt.rc_context({"font.family": family, "axes.unicode_minus": False}):
        fig, ax = plt.subplots(figsize=(6.6, 2.8), layout="constrained")
        ax.imshow(values, aspect="auto", cmap=colors, norm=TwoSlopeNorm(vmin=-span, vcenter=0, vmax=span))
        for i, row in enumerate(values):
            for j, value in enumerate(row):
                ax.text(j, i, f"{value:+.2f}%", ha="center", va="center", fontsize=9)
        ax.set_yticks(range(len(windows)), windows.origin)
        ax.set_xticks(range(4), ["3개월 뒤", "4개월 뒤", "5개월 뒤", "6개월 뒤"])
        ax.xaxis.tick_top()
        ax.tick_params(length=0, pad=5)
        for spine in ax.spines.values():
            spine.set_visible(False)
        fig.savefig(OUT / "rate_window.png", dpi=220, facecolor="white")
        plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    candidates = screen_titles()
    annual, pairs, within = grade_annual()
    months, rate = rate_rule()
    targets = pd.read_csv(DATA / "price_targets.csv").merge(
        pd.read_csv(DATA / "ledger.csv")[["id", "year", "published", "kind"]], on="id", validate="one_to_one")
    assert targets.kind.eq("price_target").all() and targets.peak_month.str[:4].astype(int).eq(targets.year).all()
    targets["reached"] = targets.observed_peak_krw_100m.ge(targets.target_krw_100m)
    targets["shortfall_krw_100m"] = (targets.target_krw_100m - targets.observed_peak_krw_100m).clip(lower=0)
    outputs = {"screen_candidates": candidates, "screen_flow": screen_flow(candidates),
               "annual_claim_scores": annual, "matched_targets": pairs, "within_survey_scores": within,
               "annual_price_definitions": annual_price_sensitivity(annual.year),
               "rate_event_months": months, "rate_rule": rate, "jeonse_episodes": listings_rule(),
               "spoken_rate_window": check_spoken_rate_window(months), "price_target_scores": targets,
               "earlier_rate_hikes": earlier_hikes()}
    for name, frame in outputs.items():
        frame.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8-sig")
    plot_rate_window(outputs["spoken_rate_window"])
    print(candidates.groupby("media").size().to_dict(), "matched targets", len(pairs))
    print(outputs["annual_price_definitions"].to_string(index=False))
    print(rate.to_string(index=False))


if __name__ == "__main__":
    main()
