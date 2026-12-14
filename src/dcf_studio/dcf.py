"""Discounted cash flow valuation engine."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from dcf_studio.exceptions import ValuationInputError


@dataclass(frozen=True)
class DCFInputs:
    """Inputs required for a standard enterprise-value DCF."""

    forecast: pd.DataFrame
    discount_rate: float
    terminal_growth_rate: float
    cash: float
    debt: float
    shares_outstanding: float


@dataclass(frozen=True)
class DCFResult:
    """DCF valuation outputs."""

    forecast_pv: pd.DataFrame
    terminal_value: float
    pv_terminal_value: float
    enterprise_value: float
    equity_value: float
    intrinsic_value_per_share: float
    cash: float
    debt: float
    shares_outstanding: float
    discount_rate: float
    terminal_growth_rate: float

    @property
    def terminal_share(self) -> float | None:
        """Signed terminal contribution is interpretable only for positive EV."""
        return self.pv_terminal_value / self.enterprise_value if self.enterprise_value > 0 else None

    @property
    def pv_of_forecast_cash_flows(self) -> float:
        return float(self.forecast_pv["PV Free Cash Flow"].sum())


def calculate_dcf(inputs: DCFInputs) -> DCFResult:
    """Calculate enterprise value, equity value, and intrinsic value per share.

    The model uses the standard enterprise-value DCF structure: projected free cash flows are discounted at WACC,
    terminal value is estimated with Gordon Growth, then net debt is bridged from enterprise value to equity value.
    """
    _validate_inputs(inputs)

    projection = inputs.forecast.copy()
    if "Free Cash Flow" not in projection.columns:
        raise ValuationInputError("Forecast must include a Free Cash Flow column.")

    if not projection.index.is_unique or not projection.columns.is_unique:
        raise ValuationInputError("Forecast years and columns must be unique.")
    years = pd.to_numeric(projection.index, errors="coerce").to_numpy(dtype=float)
    if not np.isfinite(years).all() or (years % 1 != 0).any() or (np.diff(np.sort(years)) != 1).any():
        raise ValuationInputError("Use consecutive integer forecast years.")
    projection = projection.iloc[np.argsort(years)].copy()
    flows = pd.to_numeric(projection["Free Cash Flow"], errors="coerce")
    if flows.isna().any() or not np.isfinite(flows).all():
        raise ValuationInputError("Every forecast cash flow must be finite.")
    projection["Free Cash Flow"] = flows.astype(float)
    periods = range(1, len(projection) + 1)
    projection["Discount Factor"] = [1 / ((1 + inputs.discount_rate) ** period) for period in periods]
    projection["PV Free Cash Flow"] = projection["Free Cash Flow"] * projection["Discount Factor"]

    final_fcf = float(projection["Free Cash Flow"].iloc[-1])
    # Gordon Growth terminal value: final forecast FCF grown into year n+1, capitalized by WACC less terminal growth.
    terminal_value = (
        final_fcf * (1 + inputs.terminal_growth_rate) / (inputs.discount_rate - inputs.terminal_growth_rate)
    )
    pv_terminal_value = terminal_value * float(projection["Discount Factor"].iloc[-1])
    enterprise_value = float(projection["PV Free Cash Flow"].sum() + pv_terminal_value)
    equity_value = enterprise_value - inputs.debt + inputs.cash
    intrinsic_value_per_share = equity_value / inputs.shares_outstanding

    return DCFResult(
        forecast_pv=projection,
        terminal_value=terminal_value,
        pv_terminal_value=pv_terminal_value,
        enterprise_value=enterprise_value,
        equity_value=equity_value,
        intrinsic_value_per_share=intrinsic_value_per_share,
        cash=inputs.cash,
        debt=inputs.debt,
        shares_outstanding=inputs.shares_outstanding,
        discount_rate=inputs.discount_rate,
        terminal_growth_rate=inputs.terminal_growth_rate,
    )


def _validate_inputs(inputs: DCFInputs) -> None:
    if not np.isfinite(
        [inputs.discount_rate, inputs.terminal_growth_rate, inputs.cash, inputs.debt, inputs.shares_outstanding]
    ).all():
        raise ValuationInputError("Valuation assumptions must be finite.")
    if inputs.terminal_growth_rate <= -1:
        raise ValuationInputError("Terminal growth must exceed -100%.")
    if inputs.forecast.empty:
        raise ValuationInputError("Forecast cannot be empty.")
    if inputs.discount_rate <= 0:
        raise ValuationInputError("Discount rate must be positive.")
    if inputs.discount_rate <= inputs.terminal_growth_rate:
        raise ValuationInputError("Discount rate must be greater than terminal growth rate.")
    if inputs.shares_outstanding <= 0:
        raise ValuationInputError("Shares outstanding must be greater than zero.")
    if inputs.cash < 0 or inputs.debt < 0:
        raise ValuationInputError("Cash and debt cannot be negative.")
