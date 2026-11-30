import { readdirSync, readFileSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

/** Team decision (appendix K): no label-model measure anywhere in the UI. One plain sentence in step 9 may say it was tried and excluded. */
const root = fileURLToPath(new URL("..", import.meta.url));
const walk = (dir: string): string[] => readdirSync(dir).flatMap((n) => (statSync(join(dir, n)).isDirectory() ? walk(join(dir, n)) : [join(dir, n)]));
const WORDS = new RegExp(["l" + "lm", "L" + "LM", "son" + "net", "Son" + "net", "op" + "us", "Op" + "us", "cla" + "ude", "Cla" + "ude"].join("|"));

describe("no LLM content in the web source", () => {
  const files = walk(root).filter((f) => /\.(tsx?|css)$/.test(f) && !f.endsWith("noLlm.test.ts"));
  const hits = files.flatMap((f) => readFileSync(f, "utf-8").split("\n").map((line, i) => ({ f: f.replace(root, ""), line, i: i + 1 })).filter((x) => WORDS.test(x.line)));
  it("only the single step-9 exclusion sentence remains", () => {
    const where = hits.map((h) => h.f);
    expect(where.filter((w) => !/Step9Conclusion/.test(w))).toEqual([]);
    expect(where).toHaveLength(1);
    expect(hits[0].line).toMatch(/제외/);
    expect(hits[0].line).not.toMatch(/\d/);
  });
  it("the bundle has no label-model blocks", () => {
    const b = JSON.parse(readFileSync(join(root, "../public/data/bundle.json"), "utf-8")) as Record<string, unknown>;
    expect(Object.keys(b).filter((k) => WORDS.test(k))).toEqual([]);
  });
});
