import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { EASY_SUMMARIES, WHY_ITEMS } from "./easy";
import { GLOSSARY, searchGlossary, TERM_IDS, type GlossaryEntry } from "./glossary";
import { STEPS } from "./steps";

const SRC = fileURLToPath(new URL("..", import.meta.url));

function tsxFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return tsxFiles(path);
    return path.endsWith(".tsx") ? [path] : [];
  });
}

const files = tsxFiles(SRC).map((path) => ({ path: path.slice(SRC.length), text: readFileSync(path, "utf8") }));
/** <Term id="x"> and <Term id="x" ...> usages, by file */
const usages = files.flatMap((f) => [...f.text.matchAll(/<Term\b([^>]*)>/g)].map((m) => ({ file: f.path, attrs: m[1] })));

describe("glossary tooltips", () => {
  it("are used across the deck", () => {
    expect(usages.length).toBeGreaterThan(60);
  });

  it("only use literal ids that exist in the glossary", () => {
    const problems: string[] = [];
    for (const u of usages) {
      const id = u.attrs.match(/\bid="([^"]+)"/)?.[1];
      if (!id) problems.push(`${u.file}: <Term${u.attrs}> has no literal id`);
      else if (!(id in GLOSSARY)) problems.push(`${u.file}: unknown term "${id}"`);
    }
    expect(problems).toEqual([]);
  });

  it("list the step for every term a step file uses directly", () => {
    const problems: string[] = [];
    for (const f of files) {
      const step = f.path.match(/steps[\\/]Step(\d)/)?.[1];
      if (step === undefined) continue;
      for (const m of f.text.matchAll(/<Term\b[^>]*\bid="([^"]+)"/g)) {
        const entry = (GLOSSARY as Record<string, GlossaryEntry>)[m[1]];
        if (entry && !entry.steps.includes(Number(step))) problems.push(`${m[1]} is used in step ${step} but its steps are [${entry.steps}]`);
      }
    }
    expect(problems).toEqual([]);
  });

  it("covers the key terms the deck relies on", () => {
    const required = [
      "mae", "pp", "ci", "blockBootstrap", "holdout", "rolling", "purge", "baseline", "featureGroups",
      "s0", "b0", "b1", "b2", "y1", "b0c", "b0p", "randomForest", "xgboost", "linearRegression",
      "cohensD", "welch", "pValue", "multipleComparisons", "exploratory", "preregistration", "kappa",
      "llm", "shap", "kmeans", "pca", "stl", "driscollKraay", "jeonseRatio", "breakEven", "seoulFallback", "effectBound",
    ];
    expect(required.filter((id) => !(id in GLOSSARY))).toEqual([]);
  });

  it("has a short definition, an everyday example and valid steps for every entry", () => {
    for (const id of TERM_IDS) {
      const e: GlossaryEntry = GLOSSARY[id];
      expect(e.term.length, id).toBeGreaterThan(0);
      expect(e.short.length, id).toBeGreaterThan(20);
      expect(e.short.length, `${id} tooltip should stay short`).toBeLessThan(190);
      expect(e.example.length, id).toBeGreaterThan(15);
      expect(e.steps.length, id).toBeGreaterThan(0);
      for (const n of e.steps) expect(STEPS.some((s) => s.n === n), `${id} step ${n}`).toBe(true);
    }
  });

  it("search matches names, aliases and definitions", () => {
    expect(searchGlossary("")).toHaveLength(TERM_IDS.length);
    expect(searchGlossary("평균 절대 오차")).toContain("mae");
    expect(searchGlossary("ci")).toContain("ci");
    expect(searchGlossary("단원별")).toContain("blockBootstrap");
  });
});

describe("easy summaries", () => {
  it("exist for every step with question, what we did and what we found", () => {
    for (const s of STEPS) {
      const e = EASY_SUMMARIES[s.n];
      expect(e, `step ${s.n}`).toBeDefined();
      expect(e.question.length, `step ${s.n} question`).toBeGreaterThan(10);
      expect(e.did.length, `step ${s.n} did`).toBeGreaterThan(10);
      expect(e.found.length, `step ${s.n} found`).toBeGreaterThan(10);
    }
  });

  it("stay within 2–4 sentences plus an optional analogy", () => {
    for (const s of STEPS) {
      const e = EASY_SUMMARIES[s.n];
      const sentences = [e.question, e.did, e.found].join(" ").split(/(?<=[.?!])\s+/).filter(Boolean).length;
      expect(sentences, `step ${s.n}`).toBeGreaterThanOrEqual(2);
      expect(sentences, `step ${s.n}`).toBeLessThanOrEqual(5);
    }
  });

  it("have at least one '왜 이렇게 했나요?' answer per step", () => {
    for (const s of STEPS) expect(WHY_ITEMS[s.n]?.length ?? 0, `step ${s.n}`).toBeGreaterThan(0);
  });

  it("never hard-code result numbers (every figure must come from the bundle)", () => {
    const text = JSON.stringify([EASY_SUMMARIES, WHY_ITEMS]);
    // Only the proposal's pre-set thresholds (κ 0.6, ARI 0.7) may appear as decimals.
    const decimals = text.match(/\d+\.\d+/g) ?? [];
    expect(decimals.filter((d) => d !== "0.6" && d !== "0.7")).toEqual([]);
    expect(text).not.toMatch(/\d+(\.\d+)?\s?%p/);
  });

  it("are rendered by the step header for every step", () => {
    const shell = files.find((f) => f.path.endsWith("Shell.tsx"))?.text ?? "";
    expect(shell).toMatch(/<EasySummaryBox n=\{n\} \/>/);
    for (const s of STEPS) {
      const step = files.find((f) => new RegExp(`steps[\\\\/]Step${s.n}[A-Z]`).test(f.path));
      expect(step?.text, `step ${s.n} file`).toMatch(new RegExp(`<StepHeader n=\\{${s.n}\\}`));
    }
  });
});
