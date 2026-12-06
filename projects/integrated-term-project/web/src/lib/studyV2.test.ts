import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import type { StudyV2Comparison, WorkbenchBundle } from "./data";
import { EASY_SUMMARIES, WHY_ITEMS } from "./easy";
import { GLOSSARY } from "./glossary";
import { STEPS } from "./steps";
import { horizonSeals, passes, relChange, studyV2Summary } from "./studyV2";
import { STEP_VERDICTS } from "./verdicts";

const dir = fileURLToPath(new URL("../../public/data/", import.meta.url));
const bundle = JSON.parse(readFileSync(dir + "bundle.json", "utf-8")) as WorkbenchBundle;
const raw = bundle.study_v2!;
const s = studyV2Summary(raw)!;
const f2 = (v: number) => v.toFixed(2);
const f3 = (v: number) => v.toFixed(3);

describe("study v2: pre-registered primary results (h = 1)", () => {
  it("is present in the bundle with the three horizons", () => {
    expect(s).not.toBeNull();
    expect(s.horizons).toEqual([1, 3, 6]);
    expect(s.months).toBe(raw.primary.Q1.months);
  });
  it("Q1 survey and Q2 news both reject at Holm 5% with about a 6% MAE reduction", () => {
    for (const c of [s.q.Q1, s.q.Q2]) {
      expect(c.reject_5pct_holm).toBe(true);
      expect(c.holm_p!).toBeLessThan(0.05);
      expect(c.diff_b_minus_a_pp).toBeCloseTo(c.mae_b_pp - c.mae_a_pp, 5);
      expect(c.ci_95![1]).toBeLessThan(0);
      expect(relChange(c)).toBeLessThan(-0.05);
      expect(relChange(c)).toBeGreaterThan(-0.07);
    }
  });
  it("the observed gains are the size of the pre-computed minimum detectable effect", () => {
    const mde = s.power.mde_mae_difference_pp;
    expect(f3(mde)).toBe(f3(raw.power.mde_mae_difference_pp));
    expect(s.power.mde_relative_to_f_mae).toBeCloseTo(mde / s.power.f_mae_pp, 3);
    for (const c of [s.q.Q1, s.q.Q2]) {
      const ratio = Math.abs(c.diff_b_minus_a_pp) / mde;
      expect(ratio).toBeGreaterThan(0.8);
      expect(ratio).toBeLessThan(1.2);
    }
  });
});

describe("study v2: timing robustness (exploratory)", () => {
  it("weekly in-month price (F+) cuts the 1-month error by about a third", () => {
    expect(-relChange(s.fPlus1)).toBeGreaterThan(0.3);
    expect(-relChange(s.fPlus1)).toBeLessThan(0.36);
    expect(passes(s.fPlus1)).toBe(true);
  });
  it("on top of F+, survey and news add nothing significant at h = 1", () => {
    for (const c of [s.sPlus1, s.nPlus1, s.nPlusR2h1]) {
      expect(passes(c)).toBe(false);
      expect(c.ci_95![1]).toBeGreaterThan(0);
    }
  });
  it("news from before the survey loses the 1-month gain, removing price-report titles does not", () => {
    expect(passes(s.nR2h1)).toBe(false);
    expect(passes(s.nR3h1)).toBe(true);
  });
  it("at h = 3 survey and news gains survive every control with BH, about 6.5% over F+", () => {
    expect(passes(s.s3)).toBe(true);
    expect(passes(s.n3)).toBe(true);
    expect(s.rob3.length).toBeGreaterThan(0);
    expect(s.rob3.every(passes)).toBe(true);
    const over = s.rob3Gains.filter((c) => c.b === "S+" || c.b === "N+");
    expect(over).toHaveLength(2);
    for (const c of over) expect(f2(-relChange(c) * 100)).toMatch(/^6\.[4-6]/);
  });
  it("at h = 6 nothing is significant, and Q2b (news over survey) is null at every horizon", () => {
    expect(s.ridge6.length).toBeGreaterThan(0);
    expect(s.ridge6.every((c) => !passes(c))).toBe(true);
    expect(s.q2b).toHaveLength(3);
    expect(s.q2b.every((c) => !passes(c) && c.ci_95![1] >= 0)).toBe(true);
  });
  it("horizonRows lists each comparison once and in a stable order", () => {
    for (const h of s.horizons) {
      const labels = s.horizonRows(h).map((c: StudyV2Comparison) => `${c.b}|${c.a}`);
      expect(new Set(labels).size).toBe(labels.length);
    }
    expect(s.horizonRows(1).slice(0, 2).map((c) => c.b)).toEqual(["S", "N"]);
  });
});

describe("study v2: side results", () => {
  it("Q3: news tone tracks the KB price outlook (level r about 0.69)", () => {
    expect(f2(s.price.level.r)).toBe("0.69");
    expect(s.price.bh_q_level).toBeLessThan(0.001);
    expect(s.price.level.n_effective).toBeLessThan(s.price.level.n);
  });
  it("district gains are not stable: first/second-half rank correlation is near zero and shuffled news matches it", () => {
    for (const d of [s.districts.Q1, s.districts.Q2]) {
      expect(d.districts).toHaveLength(25);
      expect(Math.abs(d.stability_spearman)).toBeLessThan(0.2);
      expect(d.stability_perm_p_one_sided).toBeGreaterThan(0.1);
      expect(d.placebo_share_at_least_real).toBeGreaterThan(0.1);
    }
  });
});

describe("study v2: verdict seals and registry", () => {
  it("the verdict flags give 1 month timing, 3 months survey replicated with weak news, 6 months none", () => {
    expect(s.verdict).toEqual({ h1Timing: true, h3Information: true, h6None: true, h3SurveyReplicated: true, h3NewsWeak: true });
    const seals = horizonSeals(s.verdict);
    expect(seals.map((x) => x.caption)).toEqual(["정보 시점 효과", "설문 심리 효과 재현됨 / 뉴스는 약함", "없음"]);
    expect(seals.map((x) => x.tentative)).toEqual([false, false, false]);
  });
  it("without the replication the 3-month seal stays the tentative information seal", () => {
    const seals = horizonSeals({ ...s.verdict, h3SurveyReplicated: false, h3NewsWeak: false });
    expect(seals[1].caption).toBe("심리 정보 효과 있음");
    expect(seals[1].tentative).toBe(true);
  });
  it("falls back to a withheld verdict when a flag is false", () => {
    const seals = horizonSeals({ h1Timing: false, h3Information: false, h6None: false, h3SurveyReplicated: false, h3NewsWeak: false });
    expect(seals.every((x) => x.caption === "판정 보류")).toBe(true);
  });
  it("step 10 is registered after step 9 with a seal, summary and method answers", () => {
    expect(STEPS.map((x) => x.n)).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
    expect(STEPS[10].short).toBe("연구 v2");
    expect(STEP_VERDICTS[10].seal.join(" ")).toBe("시점 효과");
    expect(EASY_SUMMARIES[10].found).toContain("정보 시점");
    expect(EASY_SUMMARIES[10].found).toContain("재현");
    expect(WHY_ITEMS[10].length).toBeGreaterThan(0);
  });
  it("defines the four required glossary terms for step 10", () => {
    for (const id of ["ridge", "fixedEffect", "mde", "infoTiming"] as const) {
      expect(GLOSSARY[id].steps).toContain(10);
    }
    expect(GLOSSARY.ridge.term).toBe("릿지 회귀");
    expect(GLOSSARY.fixedEffect.term).toBe("고정효과");
    expect(GLOSSARY.mde.term).toBe("최소 탐지 효과");
    expect(GLOSSARY.infoTiming.term).toBe("정보 시점 효과");
  });
});

describe("study v2: §9-§10 replication, placebo, wide alpha, deep learning, YouTube", () => {
  const rep = s.rep!;
  const ext = s.ext!;
  const yt = s.yt!;
  it("C2 replicates: Holm-significant, interval below 0, no placebo draw beats it, direction equals always-up", () => {
    expect(rep.c2Pass).toBe(true);
    expect(rep.c2.ci_95![1]).toBeLessThan(0);
    expect(rep.c2.strong_placebo!.at_least_as_good).toBe(0);
    expect(rep.c2.strong_placebo!.draws).toBe(200);
    expect(rep.c2.direction_b!.hit_rate).toBe(rep.c2.direction_b!.always_up_hit_rate);
    expect(rep.c2Limit).toContain("2017");
  });
  it("the placebo table covers Q1, Q2, §8 S+/N+ and C2; the narrow grid reproduces the stored results", () => {
    expect(rep.placeboRows.map((x) => x.key)).toEqual(["Q1", "Q2", "R8_S+", "R8_N+", "C2"]);
    expect(rep.placeboRows.map((x) => x.horizon)).toEqual([1, 1, 3, 3, 3]);
    for (const x of rep.r.recomputes) expect(x.narrow_grid.strong_placebo!.at_least_as_good).toBe(0);
  });
  it("the wide grid keeps all but the §8 news h = 3 gain, whose interval touches 0", () => {
    expect(rep.news3Unstable).toBe(true);
    expect(rep.news3!.wide_grid.ci_95![1]).toBeGreaterThanOrEqual(0);
    for (const x of rep.recomputes.filter((r) => r.name !== "R8_N+")) expect(x.wide_grid.ci_95![1]).toBeLessThan(0);
  });
  it("the deep learning classifier beats TF-IDF on the same holdout; the index gains split as described", () => {
    expect(ext.dl.n).toBe(ext.tf.n);
    expect(ext.gain.accuracy).toBeGreaterThan(0.05);
    expect(ext.gain.macroF1).toBeGreaterThan(0);
    expect(ext.gain.kappa).toBeGreaterThan(0);
    expect(ext.n1Even).toBe(true);
    expect(ext.np1Zero).toBe(true);
    expect(ext.np3Late).toBe(true);
  });
  it("YouTube: eight comparisons, none significant, very few videos per month", () => {
    expect(yt.rows).toHaveLength(8);
    expect(yt.sig).toBe(0);
    expect(yt.m.title_coverage_from_origins.per_month_median).toBeLessThanOrEqual(1);
  });
  it("YouTube expanded sample (§10.2): four comparisons, no gain at 3 months, worse at 1 month, verdict derived", () => {
    const x = s.ytx!;
    expect(x.rows).toHaveLength(4);
    expect(x.x.bh_family).toHaveLength(4);
    expect(x.x.collection.videos_selected).toBe(x.m.videos);
    expect(x.sig).toBe(0);
    expect(x.noGain3).toBe(true);
    expect(x.worse1).toBe(true);
    for (const c of x.rows.filter((r) => r.horizon === 1)) expect(c.ci_95![0]).toBeGreaterThan(0);
    for (const c of x.rows.filter((r) => r.horizon === 3)) expect(c.ci_95![0]).toBeLessThan(0);
    expect(x.noEffect).toBe(true);
    expect(x.m.count_distribution_from_origins.median).toBeGreaterThan(x.prevMedian! * 10);
  });
  it("defines the new glossary terms for step 10", () => {
    for (const id of ["confirmatory", "replication", "arPlacebo", "fineTuning"] as const) expect(GLOSSARY[id].steps).toContain(10);
  });
});

describe("study v2: step 10 source keeps numbers in the bundle", () => {
  const src = readFileSync(fileURLToPath(new URL("../steps/Step10StudyV2.tsx", import.meta.url)), "utf-8");
  it("has no decimal literal in text (every decimal comes from fmt of a bundle value)", () => {
    const stripped = src.replace(/className="[^"]*"/g, "").replace(/\[--seal-size:[^\]]*\]/g, "");
    expect(stripped.match(/(?<![\w.[-])\d+\.\d+(?![\w])/g) ?? []).toEqual([]);
  });
  it("never mentions transcripts' collection or label-model wording", () => {
    expect(src).not.toMatch(/IP|차단|수집이/);
  });
  it("never renders the bundle's English or raw notice strings", () => {
    expect(src).not.toMatch(/\.notice\b/);
    expect(src).not.toMatch(/design\.evaluation|design\.tests/);
  });
});
