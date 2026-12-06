import { describe, expect, it } from "vitest";
import { compareInterest, compareScenarios, DecisionInputError, sensitivityCurve } from "./decision";

// Expected values were produced by running housing_workbench.decision in Python
// (uv run python -c "from housing_workbench.decision import ...") on 2026-11-28.

describe("compareInterest matches decision.py", () => {
  it("reproduces the Streamlit default case", () => {
    const r = compareInterest({
      purchase_price: 800_000_000,
      deposit: 600_000_000,
      equity: 400_000_000,
      purchase_rate: 4.0,
      rent_rate: 4.0,
      months: 24,
    });
    expect(r).toEqual({
      purchase_loan: 400_000_000,
      rent_loan: 200_000_000,
      purchase_interest: 32_000_000,
      rent_interest: 16_000_000,
      extra_cost: 16_000_000,
      break_even_pct: 2.0,
    });
  });

  it("reproduces floating point results for asymmetric rates", () => {
    const r = compareInterest({
      purchase_price: 1_250_000_000,
      deposit: 700_000_000,
      equity: 300_000_000,
      purchase_rate: 4.35,
      rent_rate: 3.8,
      months: 24,
    });
    expect(r.purchase_loan).toBe(950_000_000);
    expect(r.rent_loan).toBe(400_000_000);
    expect(r.purchase_interest).toBeCloseTo(82649999.99999999, 6);
    expect(r.rent_interest).toBeCloseTo(30400000.0, 6);
    expect(r.extra_cost).toBeCloseTo(52249999.999999985, 6);
    expect(r.break_even_pct).toBeCloseTo(4.179999999999999, 12);
  });

  it("clamps loans at zero when equity exceeds both prices", () => {
    const r = compareInterest({
      purchase_price: 500_000_000,
      deposit: 300_000_000,
      equity: 650_000_000,
      purchase_rate: 3.2,
      rent_rate: 2.9,
      months: 36,
    });
    expect(r).toEqual({
      purchase_loan: 0,
      rent_loan: 0,
      purchase_interest: 0,
      rent_interest: 0,
      extra_cost: 0,
      break_even_pct: 0,
    });
  });

  it("raises the same validation messages", () => {
    const base = { deposit: 1, equity: 0, purchase_rate: 1, rent_rate: 1 };
    expect(() => compareInterest({ ...base, purchase_price: 0 })).toThrow(
      "매수가와 전세보증금은 0보다 커야 합니다.",
    );
    expect(() => compareInterest({ ...base, purchase_price: 1, equity: -1 })).toThrow(
      "자기자본은 유한한 0 이상의 값이어야 합니다.",
    );
    expect(() => compareInterest({ ...base, purchase_price: 1, months: 121 })).toThrow(
      "기간은 1~120개월의 정수여야 합니다.",
    );
    expect(() => compareInterest({ ...base, purchase_price: 1, months: 121 })).toThrow(
      DecisionInputError,
    );
  });
});

describe("compareScenarios matches decision.py", () => {
  it("defaults to interest only", () => {
    const r = compareScenarios({
      purchase_price: 800_000_000,
      deposit: 600_000_000,
      equity: 400_000_000,
      purchase_rate: 4.0,
      rent_rate: 4.0,
    });
    expect(r).toEqual({
      interest_difference: 16_000_000,
      transaction_and_holding_difference: 0,
      unused_equity_return_difference: 0,
      extra_buy_cost: 16_000_000,
      break_even_pct: 2.0,
      assumed_price_change_pct: 0,
      buy_now_advantage: -16_000_000,
    });
  });

  it("adds fees, holding cost and price change", () => {
    const r = compareScenarios({
      purchase_price: 1_250_000_000,
      deposit: 700_000_000,
      equity: 300_000_000,
      purchase_rate: 4.35,
      rent_rate: 3.8,
      months: 24,
      buy_entry_cost: 45_000_000,
      rent_entry_cost: 3_000_000,
      buy_annual_holding_cost: 4_000_000,
      rent_terminal_purchase_cost: 48_000_000,
      opportunity_rate: 3.0,
      assumed_price_change_pct: 5.5,
    });
    expect(r.interest_difference).toBeCloseTo(52249999.999999985, 6);
    expect(r.transaction_and_holding_difference).toBeCloseTo(2_000_000, 6);
    expect(r.unused_equity_return_difference).toBe(0);
    expect(r.extra_buy_cost).toBeCloseTo(54249999.999999985, 6);
    expect(r.break_even_pct).toBeCloseTo(4.339999999999998, 12);
    expect(r.buy_now_advantage).toBeCloseTo(14500000.000000015, 6);
  });

  it("counts the renter's unused equity return over 36 months", () => {
    const r = compareScenarios({
      purchase_price: 500_000_000,
      deposit: 300_000_000,
      equity: 650_000_000,
      purchase_rate: 3.2,
      rent_rate: 2.9,
      months: 36,
      buy_entry_cost: 10_000_000,
      buy_annual_holding_cost: 2_000_000,
      opportunity_rate: 4.5,
      assumed_price_change_pct: -12,
    });
    expect(r.transaction_and_holding_difference).toBeCloseTo(16_000_000, 6);
    expect(r.unused_equity_return_difference).toBeCloseTo(27_000_000, 6);
    expect(r.extra_buy_cost).toBeCloseTo(43_000_000, 6);
    expect(r.break_even_pct).toBeCloseTo(8.6, 12);
    expect(r.buy_now_advantage).toBeCloseTo(-103_000_000, 6);
  });

  it("rejects invalid assumptions like Python", () => {
    const base = { purchase_price: 1, deposit: 1, equity: 0, purchase_rate: 1, rent_rate: 1 };
    expect(() => compareScenarios({ ...base, assumed_price_change_pct: -101 })).toThrow(
      "가격 변동률 가정은 -100% 이상의 유한한 숫자여야 합니다.",
    );
    expect(() => compareScenarios({ ...base, buy_entry_cost: -1 })).toThrow(
      "비용과 기회수익률은 유한한 0 이상의 숫자여야 합니다.",
    );
  });

  it("builds the -30..30% sensitivity grid in 만원", () => {
    const curve = sensitivityCurve(800_000_000, 16_000_000);
    expect(curve).toHaveLength(31);
    expect(curve[0]).toEqual({ change: -30, advantage: -25_600 });
    expect(curve[15]).toEqual({ change: 0, advantage: -1_600 });
  });
});
