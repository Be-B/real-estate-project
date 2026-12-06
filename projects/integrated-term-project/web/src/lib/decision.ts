/**
 * Faithful TypeScript port of src/housing_workbench/decision.py.
 * 고정 자기자본의 단순 이자 비교와 사용자 비용 가정 장부. 세금·가격 예측 모델이 아니다.
 * Money is WON, annual rates are PERCENT, both loans use simple interest.
 */

export class DecisionInputError extends Error {}

export interface InterestComparison {
  purchase_loan: number;
  rent_loan: number;
  purchase_interest: number;
  rent_interest: number;
  extra_cost: number;
  break_even_pct: number;
}

export interface InterestInput {
  purchase_price: number;
  deposit: number;
  equity: number;
  purchase_rate: number;
  rent_rate: number;
  months?: number;
}

const isNumber = (value: unknown): value is number =>
  typeof value === "number" && !Number.isNaN(value);

export function compareInterest(input: InterestInput): InterestComparison {
  const { purchase_price, deposit, equity, purchase_rate, rent_rate } = input;
  const months = input.months ?? 24;
  const named: [string, unknown][] = [
    ["매수가", purchase_price],
    ["보증금", deposit],
    ["자기자본", equity],
    ["매수 금리", purchase_rate],
    ["전세 금리", rent_rate],
  ];
  for (const [name, value] of named) {
    if (typeof value !== "number") {
      throw new DecisionInputError(`${name}은 숫자로 입력해야 합니다.`);
    }
    if (!Number.isFinite(value) || (value as number) < 0) {
      throw new DecisionInputError(`${name}은 유한한 0 이상의 값이어야 합니다.`);
    }
  }
  if (purchase_price <= 0 || deposit <= 0) {
    throw new DecisionInputError("매수가와 전세보증금은 0보다 커야 합니다.");
  }
  if (!Number.isInteger(months) || months < 1 || months > 120) {
    throw new DecisionInputError("기간은 1~120개월의 정수여야 합니다.");
  }
  const purchase_loan = Math.max(purchase_price - equity, 0);
  const rent_loan = Math.max(deposit - equity, 0);
  const purchase_interest = (((purchase_loan * purchase_rate) / 100) * months) / 12;
  const rent_interest = (((rent_loan * rent_rate) / 100) * months) / 12;
  const extra_cost = purchase_interest - rent_interest;
  const break_even_pct = (100 * extra_cost) / purchase_price;
  if (![purchase_interest, rent_interest, extra_cost, break_even_pct].every(Number.isFinite)) {
    throw new DecisionInputError("입력값이 계산 범위를 초과합니다.");
  }
  return { purchase_loan, rent_loan, purchase_interest, rent_interest, extra_cost, break_even_pct };
}

export interface ScenarioComparison {
  interest_difference: number;
  transaction_and_holding_difference: number;
  unused_equity_return_difference: number;
  extra_buy_cost: number;
  break_even_pct: number;
  assumed_price_change_pct: number;
  buy_now_advantage: number;
}

export interface ScenarioInput extends InterestInput {
  buy_entry_cost?: number;
  rent_entry_cost?: number;
  buy_annual_holding_cost?: number;
  rent_terminal_purchase_cost?: number;
  opportunity_rate?: number;
  assumed_price_change_pct?: number;
}

/**
 * Nominal cost ledger: both strategies own the same home at the end. Loans are
 * interest-only; noninterest expenses are summed without discounting. No statutory
 * rates, lending eligibility, sale at maturity or price forecast is assumed.
 */
export function compareScenarios(input: ScenarioInput): ScenarioComparison {
  const months = input.months ?? 24;
  const interest = compareInterest({ ...input, months });
  const buy_entry_cost = input.buy_entry_cost ?? 0;
  const rent_entry_cost = input.rent_entry_cost ?? 0;
  const buy_annual_holding_cost = input.buy_annual_holding_cost ?? 0;
  const rent_terminal_purchase_cost = input.rent_terminal_purchase_cost ?? 0;
  const opportunity_rate = input.opportunity_rate ?? 0;
  const assumed_price_change_pct = input.assumed_price_change_pct ?? 0;
  for (const value of [
    buy_entry_cost,
    rent_entry_cost,
    buy_annual_holding_cost,
    rent_terminal_purchase_cost,
    opportunity_rate,
  ]) {
    if (!isNumber(value) || !Number.isFinite(value) || value < 0) {
      throw new DecisionInputError("비용과 기회수익률은 유한한 0 이상의 숫자여야 합니다.");
    }
  }
  if (
    !isNumber(assumed_price_change_pct) ||
    !Number.isFinite(assumed_price_change_pct) ||
    assumed_price_change_pct < -100
  ) {
    throw new DecisionInputError("가격 변동률 가정은 -100% 이상의 유한한 숫자여야 합니다.");
  }
  const years = months / 12;
  const fees =
    buy_entry_cost + buy_annual_holding_cost * years - rent_entry_cost - rent_terminal_purchase_cost;
  const ownUnused = Math.max(input.equity - input.purchase_price, 0);
  const renterUnused = Math.max(input.equity - input.deposit, 0);
  const opportunity = (((renterUnused - ownUnused) * opportunity_rate) / 100) * years;
  const extra = interest.extra_cost + fees + opportunity;
  const advantage = (input.purchase_price * assumed_price_change_pct) / 100 - extra;
  const breakEven = (100 * extra) / input.purchase_price;
  if (![fees, opportunity, extra, advantage, breakEven].every(Number.isFinite)) {
    throw new DecisionInputError("입력값이 계산 범위를 초과합니다.");
  }
  return {
    interest_difference: interest.extra_cost,
    transaction_and_holding_difference: fees,
    unused_equity_return_difference: opportunity,
    extra_buy_cost: extra,
    break_even_pct: breakEven,
    assumed_price_change_pct,
    buy_now_advantage: advantage,
  };
}

/** Same grid as scenario_ui.py: -30..30 step 2, in 만원. */
export function sensitivityCurve(purchasePrice: number, extraBuyCost: number) {
  const rows: { change: number; advantage: number }[] = [];
  for (let change = -30; change <= 30; change += 2) {
    rows.push({ change, advantage: ((purchasePrice * change) / 100 - extraBuyCost) / 10_000 });
  }
  return rows;
}
