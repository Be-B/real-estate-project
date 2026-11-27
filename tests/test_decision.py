import math

import pytest

from housing_workbench.decision import compare_interest, compare_scenarios


def test_equal_capital_interest_fixture():
    result = compare_interest(
        purchase_price=800_000_000,
        deposit=600_000_000,
        equity=400_000_000,
        purchase_rate=4,
        rent_rate=4,
    )
    assert result.purchase_interest == 32_000_000
    assert result.rent_interest == 16_000_000
    assert result.extra_cost == 16_000_000
    assert result.break_even_pct == 2


def test_opposite_rates_can_make_jeonse_interest_higher():
    result = compare_interest(
        purchase_price=800_000_000,
        deposit=600_000_000,
        equity=400_000_000,
        purchase_rate=2,
        rent_rate=8,
    )
    assert result.extra_cost == -16_000_000
    assert result.break_even_pct == -2


def test_no_loan_principal_is_miscounted_as_cost():
    result = compare_interest(
        purchase_price=800_000_000,
        deposit=600_000_000,
        equity=900_000_000,
        purchase_rate=4,
        rent_rate=4,
    )
    assert result.purchase_loan == result.rent_loan == result.extra_cost == 0


@pytest.mark.parametrize("value", [math.inf, -math.inf, math.nan, -1, True])
def test_invalid_financial_inputs_rejected(value):
    with pytest.raises(ValueError):
        compare_interest(
            purchase_price=800_000_000,
            deposit=600_000_000,
            equity=value,
            purchase_rate=4,
            rent_rate=4,
        )


def test_zero_price_does_not_divide_by_zero():
    with pytest.raises(ValueError):
        compare_interest(
            purchase_price=0, deposit=600_000_000, equity=400_000_000, purchase_rate=4, rent_rate=4
        )


def test_scenario_ledger_independent_cost_and_break_even_fixture():
    result = compare_scenarios(
        purchase_price=800_000_000,
        deposit=600_000_000,
        equity=700_000_000,
        purchase_rate=4,
        rent_rate=4,
        buy_entry_cost=8_000_000,
        rent_entry_cost=1_000_000,
        buy_annual_holding_cost=2_000_000,
        rent_terminal_purchase_cost=8_000_000,
        opportunity_rate=3,
        assumed_price_change_pct=5,
    )
    # Interest8m +fees(8+4-1-8)=3m +renter's spare100m*3%*2=6m.
    assert result.extra_buy_cost == 17_000_000
    assert result.break_even_pct == 2.125
    assert result.buy_now_advantage == 23_000_000


def test_spare_equity_returns_count_only_cash_unused_by_each_strategy():
    result = compare_scenarios(
        purchase_price=800_000_000,
        deposit=600_000_000,
        equity=900_000_000,
        purchase_rate=4,
        rent_rate=4,
        opportunity_rate=3,
    )
    assert result.interest_difference == 0
    assert result.unused_equity_return_difference == 12_000_000
    assert result.buy_now_advantage == -12_000_000
