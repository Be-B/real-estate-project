import { describe, expect, it } from "vitest";
import { toCsv } from "./csv";

describe("toCsv", () => {
  it("adds metadata columns, BOM and guards spreadsheet formulas", () => {
    const text = toCsv([{ gu: "=cmd", value: 1.5, note: 'a,"b"' }], { is_demo: false, run_id: "r1" });
    expect(text.startsWith("﻿")).toBe(true);
    const [header, row] = text.slice(1).trim().split("\r\n");
    expect(header.split(",").slice(0, 5)).toEqual(["gu", "value", "note", "is_demo", "run_id"]);
    expect(row.startsWith("'=cmd,1.5,\"a,\"\"b\"\"\",False,r1")).toBe(true);
  });
});
