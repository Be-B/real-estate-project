"""Runner for the §7 validation (RQ2–RQ6). Reads the private index and KB data, writes aggregates.

housing-nsi validate rq2      # lead correlations, Granger, RQ3/RQ4 correlation contrasts
housing-nsi validate rq5      # VAR shock + local projections
housing-nsi validate rq6      # expanding-window forecasts, DM-HLN, bootstrap, placebo
housing-nsi validate weekly   # exploratory weekly correlations
housing-nsi validate summary  # BH over exploratory p-values, verdicts → summary.json
"""

from __future__ import annotations

import json
import logging

import numpy as np
import pandas as pd

from housing_nsi import market, score
from housing_nsi import validate as v

log = logging.getLogger("housing_nsi.analysis")
INTENSITY = ("cur_pos_intensity", "cur_neg_intensity", "fut_pos_intensity", "fut_neg_intensity")
PLACEBO_RQ2 = 1000
PLACEBO_RQ6 = tuple(range(1, 21))


def _monthly() -> pd.DataFrame:
    return pd.read_csv(score.INDEX_DIR / "monthly_private.csv", dtype={"month": str}).set_index(
        "month"
    )


def _in_sample(frame: pd.DataFrame, last: str = v.SAMPLE[1]) -> pd.DataFrame:
    return frame.loc[(frame.index >= v.SAMPLE[0]) & (frame.index <= last)]


# ---------------------------------------------------------------------------- RQ2–RQ4


def rq2() -> dict:
    monthly = _monthly()
    kb = market.seoul_monthly()
    data = _in_sample(monthly[list(v.NEWS_SERIES) + list(INTENSITY)].join(kb[list(v.SURVEYS)]))
    transformed, decisions = v.stationary(data)
    news = {x: transformed[x] for x in v.NEWS_SERIES}
    out = {"sample": [str(data.index.min()), str(data.index.max())], "stationarity": decisions,
           "levels_corr_contemporaneous": {}, "surveys": {}}  # fmt: skip
    primary = []
    rng = np.random.default_rng(v.SEED)
    for s in v.SURVEYS:
        survey = transformed[s]
        lc = v.lead_correlations(survey, news)
        cols = lc["columns"]
        table = {f"{x}|{i}": {"corr": float(lc["point"][k]), "ci95": v.ci(lc["draws"][:, k])}
                 for k, (x, i) in enumerate(cols)}  # fmt: skip
        nsi_corr = [table[f"nsi|{i}"]["corr"] for i in v.LAGS]
        i_star = int(np.argmax(nsi_corr))
        p = max(1, i_star)
        fwd, rev = v.granger(survey, news["nsi"], p), v.granger(news["nsi"], survey, p)
        p_aic = v.aic_lag(survey, news["nsi"])
        sens = {"lag": p_aic, "nsi_to_s": v.granger(survey, news["nsi"], p_aic),
                "s_to_nsi": v.granger(news["nsi"], survey, p_aic)}  # fmt: skip
        others = {}
        for x in ("ensi", "cnsi", "nsi_u"):
            corr_x = [table[f"{x}|{i}"]["corr"] for i in v.LAGS]
            px = max(1, int(np.argmax(corr_x)))
            others[x] = {"argmax_lag": int(np.argmax(corr_x)), "lag": px,
                         "x_to_s": v.granger(survey, news[x], px),
                         "s_to_x": v.granger(news[x], survey, px)}  # fmt: skip

        def diff(a, b, lc=lc, cols=cols):
            ka, kb_ = cols.index(a), cols.index(b)
            d = lc["draws"][:, ka] - lc["draws"][:, kb_]
            return {"diff": float(lc["point"][ka] - lc["point"][kb_]), "ci95": v.ci(d),
                    "share_positive": float(np.mean(d > 0))}  # fmt: skip

        # AR(1) placebo for the NSI → S relation (§13-16).
        params = v.ar1_params(news["nsi"])
        real_corr = table[f"nsi|{p}"]["corr"]
        placebo_corr, placebo_f = [], []
        for _ in range(PLACEBO_RQ2):
            sim = pd.Series(v.simulate_ar1(params, len(news["nsi"]), rng), index=news["nsi"].index)
            sim = sim.where(news["nsi"].notna())
            frame = v.lagged(survey, {"x": sim}, [p])
            placebo_corr.append(float(np.corrcoef(frame.S, frame[("x", p)])[0, 1]))
            placebo_f.append(v.granger(survey, sim, p)["F"])
        intensity = v.lagged(survey, {x: transformed[x] for x in INTENSITY})
        icols = [c for c in intensity.columns if c != "S"]
        ipoint = v._corr_columns(intensity.S.to_numpy(), intensity[icols].to_numpy())
        out["surveys"][s] = {
            "name": market.SURVEY_NAMES[s],
            "n_obs": lc["n_obs"], "first": lc["first"], "last": lc["last"],
            "lead_corr": table,
            "H2a": {"argmax_lag": i_star, "max_corr": float(nsi_corr[i_star]), "pass": i_star >= 1},
            "granger_nsi_to_s": fwd, "granger_s_to_nsi": rev, "aic_sensitivity": sens,
            "other_news_granger": others,
            "H3_ensi_minus_nsi_lag1": diff(("ensi", 1), ("nsi", 1)),
            "cnsi_minus_nsi_lag1": diff(("cnsi", 1), ("nsi", 1)),
            "RQ4_nsi_minus_nsiu_lag1": diff(("nsi", 1), ("nsi_u", 1)),
            "placebo_ar1": {"draws": PLACEBO_RQ2, "lag": p, "real_corr": real_corr,
                            "p_corr": v.placebo_p(real_corr, placebo_corr),
                            "real_F": fwd["F"], "p_F": v.placebo_p(fwd["F"], placebo_f)},
            "intensity_lead_corr": {f"{x}|{i}": float(ipoint[k])
                                    for k, (x, i) in enumerate(icols)},  # fmt: skip
        }  # fmt: skip
        primary.append(fwd["p"])
        out["levels_corr_contemporaneous"][s] = {
            x: float(data[[x, s]].dropna().corr().iloc[0, 1]) for x in v.NEWS_SERIES
        }
    adjusted = v.holm(primary)
    for entry, p_adj in zip(out["surveys"].values(), adjusted, strict=True):
        entry["granger_nsi_to_s"]["p_holm"] = float(p_adj)
        reverse_p = entry["granger_s_to_nsi"]["p"]
        entry["H2"] = {"a_max_at_lag_ge1": entry["H2a"]["pass"],
                       "b_holm_reject": bool(p_adj < 0.05),
                       "c_reverse_not_rejected": bool(reverse_p >= 0.05)}  # fmt: skip
        entry["H2"]["supported"] = all(entry["H2"].values())
    price = kb["apt_sale_index"]
    ret = (100 * np.log(price).diff()).rename("ret")
    out["kb_price_return_corr"] = {x: float(pd.concat([monthly[x], ret], axis=1).loc[
        v.SAMPLE[0]:v.SAMPLE[1]].dropna().corr().iloc[0, 1]) for x in v.NEWS_SERIES}  # fmt: skip
    out["news_intercorrelation"] = (
        _in_sample(monthly[list(v.NEWS_SERIES)]).corr().round(4).to_dict()
    )
    v.write("rq2.json", out)
    return out


# ---------------------------------------------------------------------------- RQ5


def rq5() -> dict:
    monthly = _monthly()
    kb = market.seoul_monthly()
    tr = market.seoul_trade_rate()
    last = tr.index.max()
    price = 100 * np.log(kb.apt_sale_index)
    raw = pd.DataFrame({"dlp": price.diff(), "base_rate": tr.base_rate,
                        "ltrade": np.log(tr.trade_cnt), "nsi": monthly.nsi})  # fmt: skip
    raw = _in_sample(raw, last)
    transformed, decisions = v.stationary(raw)
    transformed = transformed.dropna()
    shock, p = v.var_shock(transformed[["dlp", "base_rate", "ltrade", "nsi"]])
    responses = {
        "log_kb_seoul_apt_price": price,
        "log_molit_seoul_trades": 100 * np.log(tr.trade_cnt),
        "kb_trade_activity": kb.trade_activity,
    }
    out = {"sample": [str(transformed.index.min()), str(last)], "stationarity": decisions,
           "var_lag_aic": p, "responses": {}}  # fmt: skip
    for name, y in responses.items():
        out["responses"][name] = v.local_projection(y, shock, transformed, p)
    main = out["responses"]["log_kb_seoul_apt_price"]
    hits = [r["k"] for r in main if 1 <= r["k"] <= 6 and r["beta"] > 0 and r["ci95"][0] > 0]
    out["H5"] = {"significant_positive_k": hits, "supported": bool(hits)}
    # Robustness (exploratory): buyer superiority ordered before NSI.
    rob_raw = raw.join(kb.buyer_superiority.rename("buyer"))
    rob, rob_dec = v.stationary(rob_raw[["buyer"]])
    rob_frame = transformed.join(rob).dropna()[["dlp", "base_rate", "ltrade", "buyer", "nsi"]]
    shock2, p2 = v.var_shock(rob_frame)
    out["robust_survey_orthogonal"] = {"stationarity_buyer": rob_dec["buyer"], "var_lag_aic": p2,
                                       "log_kb_seoul_apt_price": v.local_projection(
                                           price, shock2, rob_frame, p2)}  # fmt: skip
    gu = market.gu_monthly()
    panel = gu.assign(y=100 * np.log(gu.apt_sale_index))[["month", "gu_code", "y"]]
    panel = panel.loc[panel.month >= "2013-01"]
    out["panel_gu_lp"] = v.panel_lp(panel, shock, transformed, p)
    out["shock_corr_with_nsi_change"] = float(pd.concat([shock, transformed.nsi], axis=1)
                                              .dropna().corr().iloc[0, 1])  # fmt: skip
    v.write("rq5.json", out)
    return out


# ---------------------------------------------------------------------------- RQ6


def _forecast_inputs():
    monthly = _monthly()
    gu_news = pd.read_csv(score.INDEX_DIR / "gu_monthly_private.csv", dtype={"month": str,
                                                                             "gu_code": str})  # fmt: skip
    kb = market.kb_monthly()
    table = v.forecast_table(market.gu_monthly(kb), market.seoul_monthly(kb).apt_sale_index,
                             market.trade_rate_panel(), monthly, gu_news)  # fmt: skip
    return table


def _run_jobs(table, jobs, n_jobs: int):
    from joblib import Parallel, delayed

    def one(group, h, model, frame):
        return v.expanding_forecasts(frame, group, h, model, v.complete_columns(h))

    return Parallel(n_jobs=n_jobs)(delayed(one)(g, h, m, f) for g, h, m, f in jobs)


def rq6(n_jobs: int = 6, placebo: bool = True) -> dict:
    table = _forecast_inputs()
    jobs = [(g, h, m, table) for h in (1, 3, 0) for g in v.GROUPS for m in v.MODELS]
    preds = pd.concat(_run_jobs(table, jobs, n_jobs), ignore_index=True)
    v.OUT_DIR.mkdir(parents=True, exist_ok=True)
    preds.to_parquet(v.OUT_DIR / "forecasts_private.parquet", index=False)
    losses = {key: v.monthly_losses(frame)
              for key, frame in preds.groupby(["group", "horizon", "model"])}  # fmt: skip
    out = {"origins": {}, "rmse": {}, "comparisons": {}}
    for (g, h, m), loss in losses.items():
        out["rmse"][f"{g}|h{h}|{m}"] = {"rmse": float(np.sqrt(loss.se.mean())),
                                        "mae": float(loss.ae.mean()), "origins": int(len(loss))}  # fmt: skip
    pairs = {"FN-F": ("F", "FN"), "SN-S": ("S", "SN"), "S-F": ("F", "S"), "FNU-F": ("F", "FNU")}
    for name, (a, b) in pairs.items():
        for h in (1, 3, 0):
            for m in v.MODELS:
                out["comparisons"][f"{name}|h{h}|{m}"] = v.improvement(
                    losses[(a, h, m)], losses[(b, h, m)], h
                )
    for fam in ("FN-F", "SN-S"):
        keys = [f"{fam}|h{h}|{m}" for h in (1, 3) for m in v.MODELS]
        adjusted = v.holm([out["comparisons"][k]["dm_squared"]["p_one_sided"] for k in keys])
        for k, p_adj in zip(keys, adjusted, strict=True):
            out["comparisons"][k]["dm_squared"]["p_holm"] = float(p_adj)
            out["comparisons"][k]["holm_reject"] = bool(p_adj < 0.05)
        out[f"{fam}_family_any_reject"] = any(out["comparisons"][k]["holm_reject"] for k in keys)
    # RQ4 (exploratory): improvement of FN over F minus improvement of FNU over F.
    rq4 = {}
    rng = np.random.default_rng(v.SEED)
    for h in (1, 3):
        for m in v.MODELS:
            f, fn, fnu = losses[("F", h, m)], losses[("FN", h, m)], losses[("FNU", h, m)]
            j = f.join(fn, rsuffix="_fn").join(fnu, rsuffix="_fnu")
            imp = lambda a, b: (1 - np.sqrt(b.mean()) / np.sqrt(a.mean())) * 100  # noqa: E731
            point = imp(j.se, j.se_fn) - imp(j.se, j.se_fnu)
            draws = []
            for _ in range(v.BOOT_N):
                idx = v.block_indices(len(j), 2 * h + 1, rng)
                s = j.iloc[idx]
                draws.append(imp(s.se, s.se_fn) - imp(s.se, s.se_fnu))
            rq4[f"h{h}|{m}"] = {"diff_pct_points": float(point), "ci95": v.ci(np.array(draws))}
    out["RQ4_FN_minus_FNU_improvement"] = rq4
    if placebo:
        placebo_jobs = []
        for seed in PLACEBO_RQ6:
            fake = v.placebo_table(table, seed)
            placebo_jobs += [("FN", h, m, fake) for h in (1, 3) for m in v.MODELS]
        results = _run_jobs(table, placebo_jobs, n_jobs)
        draws: dict = {}
        for (_, h, m, _), frame in zip(placebo_jobs, results, strict=True):
            imp = v.improvement(losses[("F", h, m)], v.monthly_losses(frame), h, n=1)
            draws.setdefault(f"h{h}|{m}", []).append(imp["improvement_pct"])
        out["placebo_ar1_FN-F"] = {
            k: {"seeds": list(PLACEBO_RQ6), "placebo_improvements": d,
                "real": out["comparisons"][f"FN-F|{k}"]["improvement_pct"],
                "p": v.placebo_p(out["comparisons"][f"FN-F|{k}"]["improvement_pct"], d)}
            for k, d in draws.items()}  # fmt: skip
    out["table"] = {"rows": int(len(table)), "first": str(table.month.min()),
                    "last": str(table.month.max()),
                    "complete_rows": {h: int(table.dropna(subset=v.complete_columns(h)).shape[0])
                                      for h in (0, 1, 3)}}  # fmt: skip
    v.write("rq6.json", out)
    return out


# ---------------------------------------------------------------------------- weekly


def weekly() -> dict:
    news = pd.read_csv(score.INDEX_DIR / "weekly_private.csv")
    news["week_end"] = pd.to_datetime(news.week_end)
    kb = market.kb_weekly_seoul()
    # KB survey dated d (Monday) ↔ the news week ending the day before (Sunday).
    # (Survey dates are Mondays, a few Tuesdays: take the last Sunday before the survey date.)
    day_before = (kb.index - pd.Timedelta(days=1)).normalize()
    kb_week_end = day_before - pd.to_timedelta((day_before.dayofweek + 1) % 7, unit="D")
    survey = pd.Series(kb.buyer_superiority.to_numpy(), index=kb_week_end)
    frame = news.set_index("week_end")[["nsi"]].join(survey.rename("buyer"), how="inner")
    frame = frame.loc["2014-01-01":"2026-11-30"].dropna()
    transformed, decisions = v.stationary(frame)
    lc = v.lead_correlations(transformed.buyer, {"nsi": transformed.nsi}, lags=range(0, 5))
    out = {"weeks": int(len(frame)), "stationarity": decisions,
           "lead_corr": {f"nsi|{i}": {"corr": float(lc["point"][k]), "ci95": v.ci(lc["draws"][:, k])}
                         for k, (_, i) in enumerate(lc["columns"])}}  # fmt: skip
    v.write("weekly.json", out)
    return out


# ---------------------------------------------------------------------------- summary


def summary() -> dict:
    load = lambda name: json.loads((v.OUT_DIR / name).read_text())  # noqa: E731
    r2, r5, r6 = load("rq2.json"), load("rq5.json"), load("rq6.json")
    exploratory = {}
    for s, e in r2["surveys"].items():
        exploratory[f"rq2|{s}|reverse"] = e["granger_s_to_nsi"]["p"]
        exploratory[f"rq2|{s}|aic|nsi_to_s"] = e["aic_sensitivity"]["nsi_to_s"]["p"]
        exploratory[f"rq2|{s}|aic|s_to_nsi"] = e["aic_sensitivity"]["s_to_nsi"]["p"]
        for x, o in e["other_news_granger"].items():
            exploratory[f"rq2|{s}|{x}_to_s"] = o["x_to_s"]["p"]
            exploratory[f"rq2|{s}|s_to_{x}"] = o["s_to_x"]["p"]
        exploratory[f"rq2|{s}|placebo_corr"] = e["placebo_ar1"]["p_corr"]
        exploratory[f"rq2|{s}|placebo_F"] = e["placebo_ar1"]["p_F"]
    for name, rows in r5["responses"].items():
        for r in rows:
            exploratory[f"rq5|{name}|k{r['k']}"] = r["p"]
    for r in r5["robust_survey_orthogonal"]["log_kb_seoul_apt_price"]:
        exploratory[f"rq5|robust|k{r['k']}"] = r["p"]
    for r in r5["panel_gu_lp"]:
        exploratory[f"rq5|panel|k{r['k']}"] = r["p"]
    for k, c in r6["comparisons"].items():
        if k.startswith(("FN-F|h0", "SN-S|h0", "FNU-F")):
            exploratory[f"rq6|{k}"] = c["dm_squared"]["p_one_sided"]
    for k, c in r6.get("placebo_ar1_FN-F", {}).items():
        exploratory[f"rq6|placebo|{k}"] = c["p"]
    keys = list(exploratory)
    q = v.bh([exploratory[k] for k in keys])
    bh_table = {k: {"p": exploratory[k], "q_bh": float(qq), "reject_fdr10": bool(qq < 0.10)}
                for k, qq in zip(keys, q, strict=True)}  # fmt: skip
    out = {"bh_fdr10": bh_table, "n_exploratory_tests": len(keys),
           "n_rejected": int(sum(r["reject_fdr10"] for r in bh_table.values()))}  # fmt: skip
    v.write("summary.json", out)
    return out
