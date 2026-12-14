import pandas as pd
import pytest

from dcf_studio.dcf import DCFInputs, calculate_dcf
from dcf_studio.exceptions import ValuationInputError


def forecast_frame():
    return pd.DataFrame(
        {"Free Cash Flow": [100.0, 110.0, 121.0, 133.1, 146.41]},
        index=[2025, 2026, 2027, 2028, 2029],
    )


def test_calculate_dcf_outputs_intrinsic_value():
    result = calculate_dcf(
        DCFInputs(
            forecast=forecast_frame(),
            discount_rate=0.10,
            terminal_growth_rate=0.03,
            cash=50.0,
            debt=150.0,
            shares_outstanding=10.0,
        )
    )

    assert result.terminal_value == pytest.approx(2_154.318571)
    assert result.enterprise_value == pytest.approx(1_792.207792)
    assert result.equity_value == pytest.approx(1_692.207792)
    assert result.intrinsic_value_per_share == pytest.approx(169.220779)
    assert result.pv_of_forecast_cash_flows == pytest.approx(result.forecast_pv["PV Free Cash Flow"].sum())
    assert result.equity_value == pytest.approx(result.enterprise_value - result.debt + result.cash)


def test_dcf_requires_discount_rate_above_terminal_growth():
    with pytest.raises(ValuationInputError):
        calculate_dcf(
            DCFInputs(
                forecast=forecast_frame(),
                discount_rate=0.03,
                terminal_growth_rate=0.03,
                cash=0.0,
                debt=0.0,
                shares_outstanding=10.0,
            )
        )


def test_dcf_rejects_zero_shares_outstanding():
    with pytest.raises(ValuationInputError, match="Shares outstanding"):
        calculate_dcf(
            DCFInputs(
                forecast=forecast_frame(),
                discount_rate=0.10,
                terminal_growth_rate=0.03,
                cash=0.0,
                debt=0.0,
                shares_outstanding=0.0,
            )
        )


@pytest.mark.parametrize(
    "years, flows",
    [
        ([1, 3], [1, 2]),
        ([1, 1], [1, 2]),
        ([1, 2], [None, 2]),
        ([1, 2], [1, float("inf")]),
    ],
)
def test_invalid_schedule(years, flows):
    frame = pd.DataFrame({"Free Cash Flow": flows}, index=years)
    with pytest.raises(ValuationInputError):
        calculate_dcf(DCFInputs(frame, 0.1, 0.02, 0, 0, 1))


def test_level_perpetuity_and_terminal_share():
    frame = pd.DataFrame({"Free Cash Flow": [10, 10]}, index=[2, 1])
    result = calculate_dcf(DCFInputs(frame, 0.1, 0, 0, 0, 1))
    assert result.enterprise_value == pytest.approx(100)
    assert result.terminal_share == pytest.approx(1 / 1.1**2)


@pytest.mark.parametrize("growth", [float("nan"), -1])
def test_invalid_growth(growth):
    with pytest.raises(ValuationInputError):
        calculate_dcf(DCFInputs(forecast_frame(), 0.1, growth, 0, 0, 1))
