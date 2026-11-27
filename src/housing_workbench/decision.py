"""고정 자기자본의 24개월 단순 이자 비교. 세금·가격 예측 모델이 아니다."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class InterestComparison:
    purchase_loan: float
    rent_loan: float
    purchase_interest: float
    rent_interest: float
    extra_cost: float
    break_even_pct: float


def compare_interest(
    *,
    purchase_price: float,
    deposit: float,
    equity: float,
    purchase_rate: float,
    rent_rate: float,
    months: int = 24,
) -> InterestComparison:
    """Money is WON, annual rates PERCENT. Both loans use simple interest."""
    for name, value in {
        "매수가": purchase_price,
        "보증금": deposit,
        "자기자본": equity,
        "매수 금리": purchase_rate,
        "전세 금리": rent_rate,
    }.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name}은 숫자로 입력해야 합니다.")
        if not isfinite(value) or value < 0:
            raise ValueError(f"{name}은 유한한 0 이상의 값이어야 합니다.")
    if purchase_price <= 0 or deposit <= 0:
        raise ValueError("매수가와 전세보증금은 0보다 커야 합니다.")
    if isinstance(months, bool) or not isinstance(months, int) or not 1 <= months <= 120:
        raise ValueError("기간은 1~120개월의 정수여야 합니다.")
    purchase_loan = max(purchase_price - equity, 0.0)
    rent_loan = max(deposit - equity, 0.0)
    purchase_interest = purchase_loan * purchase_rate / 100 * months / 12
    rent_interest = rent_loan * rent_rate / 100 * months / 12
    extra_cost = purchase_interest - rent_interest
    values = (purchase_interest, rent_interest, extra_cost, 100 * extra_cost / purchase_price)
    if not all(isfinite(value) for value in values):
        raise ValueError("입력값이 계산 범위를 초과합니다.")
    return InterestComparison(
        purchase_loan, rent_loan, purchase_interest, rent_interest, extra_cost, values[-1]
    )


@dataclass(frozen=True)
class ScenarioComparison:
    interest_difference: float
    transaction_and_holding_difference: float
    unused_equity_return_difference: float
    extra_buy_cost: float
    break_even_pct: float
    assumed_price_change_pct: float
    buy_now_advantage: float


def compare_scenarios(
    *,
    purchase_price: float,
    deposit: float,
    equity: float,
    purchase_rate: float,
    rent_rate: float,
    months: int = 24,
    buy_entry_cost: float = 0,
    rent_entry_cost: float = 0,
    buy_annual_holding_cost: float = 0,
    rent_terminal_purchase_cost: float = 0,
    opportunity_rate: float = 0,
    assumed_price_change_pct: float = 0,
) -> ScenarioComparison:
    """Nominal cost ledger: both strategies own the same home at the end.

    Loans are interest-only. Noninterest expenses come from the same external
    household budget and are summed without discounting. No statutory rates,
    automatic lending eligibility, sale at maturity or price forecast is assumed.
    """
    interest = compare_interest(
        purchase_price=purchase_price,
        deposit=deposit,
        equity=equity,
        purchase_rate=purchase_rate,
        rent_rate=rent_rate,
        months=months,
    )
    for value in (
        buy_entry_cost,
        rent_entry_cost,
        buy_annual_holding_cost,
        rent_terminal_purchase_cost,
        opportunity_rate,
    ):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not isfinite(value)
            or value < 0
        ):
            raise ValueError("비용과 기회수익률은 유한한 0 이상의 숫자여야 합니다.")
    if (
        isinstance(assumed_price_change_pct, bool)
        or not isinstance(assumed_price_change_pct, (int, float))
        or not isfinite(assumed_price_change_pct)
        or assumed_price_change_pct < -100
    ):
        raise ValueError("가격 변동률 가정은 -100% 이상의 유한한 숫자여야 합니다.")
    years = months / 12
    fees = (
        buy_entry_cost
        + buy_annual_holding_cost * years
        - rent_entry_cost
        - rent_terminal_purchase_cost
    )
    own_unused, renter_unused = max(equity - purchase_price, 0), max(equity - deposit, 0)
    opportunity = (renter_unused - own_unused) * opportunity_rate / 100 * years
    extra = interest.extra_cost + fees + opportunity
    advantage = purchase_price * assumed_price_change_pct / 100 - extra
    values = (fees, opportunity, extra, advantage, 100 * extra / purchase_price)
    if not all(isfinite(value) for value in values):
        raise ValueError("입력값이 계산 범위를 초과합니다.")
    return ScenarioComparison(
        interest.extra_cost,
        fees,
        opportunity,
        extra,
        100 * extra / purchase_price,
        assumed_price_change_pct,
        advantage,
    )
