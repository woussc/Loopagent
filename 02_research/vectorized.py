from __future__ import annotations

import math

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def annualized_sharpe(returns: pd.Series | np.ndarray, periods_per_year: int = TRADING_DAYS) -> float:
    series = pd.Series(returns, dtype=float).replace([np.inf, -np.inf], np.nan).dropna()
    if len(series) < 2:
        return 0.0
    std = float(series.std(ddof=1))
    if std == 0.0 or math.isnan(std):
        return 0.0
    return float(series.mean() / std * math.sqrt(periods_per_year))


def momentum_vol_target_weights(
    closes: pd.Series,
    lookback: int = 20,
    volatility_lookback: int = 20,
    target_volatility: float = 0.12,
    max_weight: float = 1.0,
) -> pd.Series:
    """Long/cash momentum weights using only information available at each close."""
    close = pd.Series(closes, dtype=float)
    returns = close.pct_change()
    momentum = close / close.shift(lookback) - 1.0
    realized_vol = returns.rolling(volatility_lookback).std(ddof=1) * math.sqrt(TRADING_DAYS)
    weights = (target_volatility / realized_vol.replace(0.0, np.nan)).clip(lower=0.0, upper=max_weight)
    weights = weights.where(momentum > 0.0, 0.0).fillna(0.0)
    return weights.astype(float)


def frictionless_vectorized_returns(
    closes: pd.Series,
    weights: pd.Series,
) -> pd.Series:
    """Vectorized paper returns with entry at the next close and PnL only afterward."""
    close = pd.Series(closes, dtype=float)
    asset_returns = close.pct_change().fillna(0.0)
    # A signal at close t is entered at close t+1; the first eligible return is t+2.
    shifted_weights = pd.Series(weights, dtype=float).shift(2).fillna(0.0)
    return shifted_weights * asset_returns


def vectorized_momentum_backtest(
    closes: pd.Series,
    lookback: int = 20,
    volatility_lookback: int = 20,
    target_volatility: float = 0.12,
    max_weight: float = 1.0,
) -> dict[str, object]:
    weights = momentum_vol_target_weights(
        closes,
        lookback=lookback,
        volatility_lookback=volatility_lookback,
        target_volatility=target_volatility,
        max_weight=max_weight,
    )
    returns = frictionless_vectorized_returns(closes, weights)
    equity = (1.0 + returns).cumprod()
    return {
        "weights": weights,
        "returns": returns,
        "equity": equity,
        "sharpe": annualized_sharpe(returns),
        "total_return": float(equity.iloc[-1] - 1.0) if len(equity) else 0.0,
        "turnover": float(weights.diff().abs().fillna(weights.abs()).sum()),
    }
