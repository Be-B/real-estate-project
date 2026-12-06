import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import type { WorkbenchBundle } from "./data";
import { appendixJSummary, DE_MEASURE_ORDER, districtEffectModel, districtEffectsSummary, ciBelowZero } from "./derived";

const dir = fileURLToPath(new URL("../../public/data/", import.meta.url));
const bundle = JSON.parse(readFileSync(dir + "bundle.json", "utf-8")) as WorkbenchBundle;
const geo = JSON.parse(readFileSync(dir + "seoul_gu.geojson", "utf-8")) as { features: { properties: { gu_code: string } }[] };

describe("appendix J: broadened query, title (J1) and body-excerpt (J2) classifier index", () => {
  const j = appendixJSummary(bundle.appendix_j)!;
  const f2 = (v?: number | null) => v?.toFixed(2);
  it("the wide query holds every original article plus about as many again", () => {
    expect(j.queryOriginal).toBe(419185);
    expect(j.queryWide).toBe(791927);
    expect(j.originalInWide).toBe(j.queryOriginal);
    expect(j.wideOnly).toBe(j.queryWide - j.queryOriginal);
    expect(f2(j.wideRatio)).toBe("1.89");
    expect(j.bodyChars).toBe(200);
  });
  it("6-month RF B1: gains J1 -0.26 and J2 -0.57, intervals exclude 0 and both beat all five shuffles", () => {
    const [j1, j2] = j.per;
    expect(f2(j1.rfB1?.mean_error_difference_pp)).toBe("-0.26");
    expect(f2(j2.rfB1?.mean_error_difference_pp)).toBe("-0.57");
    expect(ciBelowZero(j1.rfB1?.ci_95)).toBe(true);
    expect(ciBelowZero(j2.rfB1?.ci_95)).toBe(true);
    expect(j1.rfPlacebo.seeds).toBe(5);
    expect(j.rfGainsBeatShuffles).toBe(true);
  });
  it("those RF models are about 4 percentage points worse than the historical mean", () => {
    for (const p of j.per) {
      const d = p.rfVsMean!.mean_error_difference_pp;
      expect(d).toBeGreaterThan(4);
      expect(d).toBeLessThan(4.5);
      expect(p.rfVsMean!.ci_95![0]).toBeGreaterThan(0);
    }
    expect(j.rfNeverBeatsMean).toBe(true);
  });
  it("XGBoost gains are inside the shuffle range, so there is no practical forecasting gain", () => {
    expect(j.xgbWithinShuffles).toBe(true);
    for (const p of j.per) {
      expect(p.xgbPlacebo.original).toBeGreaterThanOrEqual(p.xgbPlacebo.shuffledMin);
      expect(p.xgbPlacebo.original).toBeLessThanOrEqual(p.xgbPlacebo.shuffledMax);
    }
  });
  it("12 and 24 months withhold the interval", () => {
    expect(j.per.every((p) => p.ciHorizonPending)).toBe(true);
  });
  it("body and title indexes are highly correlated at district-month level", () => {
    expect(f2(j.corr.district_month.pearson)).toBe("0.90");
  });
});

describe("appendix L: per-district effects", () => {
  const de = bundle.district_effects!;
  const s = districtEffectsSummary(de)!;
  const f2 = (v?: number | null) => v?.toFixed(2);
  it("uses all 25 district codes of the map and 5 measures x 3 models", () => {
    const codes = new Set(geo.features.map((f) => f.properties.gu_code));
    expect(codes.size).toBe(25);
    expect(DE_MEASURE_ORDER).toHaveLength(5);
    for (const m of DE_MEASURE_ORDER) {
      for (const model of ["선형회귀", "랜덤포레스트", "XGBoost"]) {
        const { real, placebo } = districtEffectModel(de, m, model);
        expect(real?.districts, `${m} ${model}`).toHaveLength(25);
        expect(placebo?.stability).toBeDefined();
        for (const d of real!.districts!) expect(codes.has(d.gu_code)).toBe(true);
      }
    }
  });
  it("primary measure is the classifier location index", () => {
    expect(s.primary).toBe("classifier_location");
  });
  it("primary RF stability (0.42) is matched by the shuffled-news placebo (0.39)", () => {
    expect(f2(s.primaryRf.rho)).toBe("0.42");
    expect(f2(s.primaryRf.placeboRho)).toBe("0.39");
    expect(s.primaryRf.stable && s.primaryRf.placeboStable).toBe(true);
  });
  it("wide-title XGBoost is stable while its placebo is not; news helps more in high-price and high-news districts", () => {
    expect(s.wideXgb.stable).toBe(true);
    expect(s.wideXgb.placeboStable).toBe(false);
    expect(s.stableNotPlacebo.map((x) => `${x.measure} ${x.model}`)).toContain("wide_title XGBoost");
    expect(s.trait("wide_title", "XGBoost", "price_level")!.spearman).toBeLessThan(0);
    expect(s.trait("wide_title", "XGBoost", "news_volume")!.spearman).toBeLessThan(0);
    expect(s.trait("wide_title", "XGBoost", "price_level")!.fdr_q).toBeLessThan(0.1);
  });
  it("lexicon XGBoost points the other way on news volume", () => {
    expect(s.trait("lexicon", "XGBoost", "news_volume")!.spearman).toBeGreaterThan(0);
  });
});
