"""Literature-informed Qlib expression factors for the autonomous R&D loop.

The ResearcherAgent in `rd_loop.py` uses this catalog as a structured hypothesis
space, then reorders future proposals from measured validation feedback.  Every
entry is a formal Qlib expression using only contemporaneous or lagged OHLCV.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from typing import Iterable


@dataclass(frozen=True)
class FactorSpec:
    name: str
    expression: str
    hypothesis: str
    family: str
    source: str
    round_hint: int

    def to_dict(self) -> dict:
        return asdict(self)


RET = "($close/Ref($close,1)-1)"
AMIHUD = f"Mean(Abs({RET})/(($vwap*$volume)+1e-12),20)"


def factor_catalog() -> list[FactorSpec]:
    """Return exactly fifty candidate factors, ten per autonomous round."""
    specs = [
        # Round 1: canonical liquidity, momentum, volatility, and volume-price hypotheses.
        FactorSpec(
            "amihud_illiq_20",
            f"Mean(Abs({RET})/(($vwap*$volume)+1e-12),20)",
            "Stocks requiring more price impact per dollar traded earn a liquidity premium.",
            "liquidity",
            "Amihud (2002), Illiquidity and stock returns; arXiv/public quant literature consensus",
            1,
        ),
        FactorSpec(
            "reversal_5",
            "(Ref($close,5)/$close)-1",
            "Short-horizon price moves partially revert after transient liquidity demand.",
            "reversal",
            "Jegadeesh (1990) and Lehmann (1990) short-term reversal literature",
            1,
        ),
        FactorSpec(
            "momentum_20",
            "($close/Ref($close,20))-1",
            "One-month continuation captures systematic underreaction in liquid equities and ETFs.",
            "momentum",
            "Jegadeesh and Titman (1993), Returns to Buying Winners and Selling Losers",
            1,
        ),
        FactorSpec(
            "realized_vol_20",
            f"Std({RET},20)",
            "Realized volatility is negatively priced cross-sectionally in defensive/lottery literature.",
            "volatility",
            "Ang, Hodrick, Xing and Zhang (2006) volatility premium literature",
            1,
        ),
        FactorSpec(
            "realized_skew_20",
            f"Skew({RET},20)",
            "Positive realized skewness is overpriced because investors pay for lottery-like payoffs.",
            "tail_risk",
            "Bali, Cakici and Whitelaw (2011), Maxing Out",
            1,
        ),
        FactorSpec(
            "volume_price_corr_20",
            "Corr($close,$volume,20)",
            "Volume-confirmed trends differ from price moves occurring on weak participation.",
            "volume_price",
            "Llorente, Michaely, Saar and Wang (2002), Dynamic volume-return relation",
            1,
        ),
        FactorSpec(
            "vol_of_vol_20",
            f"Std(Std({RET},5),20)",
            "Uncertainty about volatility is a distinct priced state variable from volatility level.",
            "volatility",
            "Baltussen, van Bekkum and van der Grient (2018) volatility-of-volatility evidence",
            1,
        ),
        FactorSpec(
            "overnight_intraday_spread_10",
            "Mean(($open/Ref($close,1))-($close/$open),10)",
            "Persistent overnight-minus-intraday return spread separates distinct clienteles and information arrival.",
            "intraday_overnight",
            "Lou, Polk and Skouras (2019), A Tug of War: Overnight versus Intraday Expected Returns",
            1,
        ),
        FactorSpec(
            "range_efficiency_20",
            "($close-Ref($close,20))/(Sum($high-$low,20)+1e-12)",
            "Directionally efficient paths contain more durable information than noisy paths.",
            "trend_quality",
            "Frazzini, Israel and Moskowitz (2018), Trading Costs and Efficient Markets inspired path-efficiency literature",
            1,
        ),
        FactorSpec(
            "volume_shock_5_60",
            "Mean($volume,5)/(Mean($volume,60)+1e-12)",
            "Abnormal attention and liquidity shocks condition short-horizon expected returns.",
            "volume_price",
            "Gervais, Kaniel and Mingelgrin (2001), High-volume return premium",
            1,
        ),
        # Round 2: liquidity and microstructure refinements.
        FactorSpec(
            "amihud_illiq_60",
            f"Mean(Abs({RET})/(($vwap*$volume)+1e-12),60)",
            "Slow-moving price impact captures structural rather than transient illiquidity.",
            "liquidity",
            "Amihud (2002); Amihud, Mendelson and Pedersen liquidity literature",
            2,
        ),
        FactorSpec(
            "volume_shock_20_60",
            "Mean($volume,20)/(Mean($volume,60)+1e-12)",
            "Persistent participation shifts carry different information than one-week attention spikes.",
            "volume_price",
            "Gervais, Kaniel and Mingelgrin (2001)",
            2,
        ),
        FactorSpec(
            "dollar_vol_stability_20",
            "Std($vwap*$volume,20)/(Mean($vwap*$volume,20)+1e-12)",
            "Stable dollar volume indicates reliable execution capacity and lower liquidity risk.",
            "liquidity",
            "Amihud, Mendelson and Pedersen (2005), Liquidity and asset prices",
            2,
        ),
        FactorSpec(
            "illiquid_reversal_interaction",
            f"((Ref($close,5)/$close)-1)*{AMIHUD}",
            "Reversal should be stronger where price impact and liquidity provision costs are high.",
            "liquidity_reversal",
            "Nagel (2012), Evaporating liquidity; short-term reversal as liquidity provision",
            2,
        ),
        FactorSpec(
            "range_pct_20",
            "Mean(($high-$low)/$close,20)",
            "Average intraday range is a robust forward-risk proxy available from OHLCV alone.",
            "volatility",
            "Parkinson (1980) and Alizadeh, Brandt and Diebold range-based volatility literature",
            2,
        ),
        FactorSpec(
            "close_location_10",
            "Mean((($close-$low)-($high-$close))/($high-$low+1e-12),10)",
            "Persistent closes near highs or lows measure buying versus selling pressure within the range.",
            "intraday_overnight",
            "Williams %R / close-location-value technical literature, recast as cross-sectional pressure",
            2,
        ),
        FactorSpec(
            "parkinson_vol_20",
            "Mean(Log($high/$low)*Log($high/$low),20)",
            "Range-based variance uses intraday extremes and detects risk missed by close-close volatility.",
            "volatility",
            "Parkinson (1980), The Extreme Value Method for Estimating the Variance of the Rate of Return",
            2,
        ),
        FactorSpec(
            "gap_frequency_20",
            f"Mean(Greater(Abs(($open/Ref($close,1))-1),0.01),20)",
            "Frequent large overnight gaps proxy discontinuous information arrival and jump risk.",
            "tail_risk",
            "Jump-risk and overnight-return literature including Ait-Sahalia and Jacod jump tests",
            2,
        ),
        FactorSpec(
            "volume_vol_corr_20",
            f"Corr(Std({RET},5),Mean($volume,5),20)",
            "Positive feedback between volume and volatility identifies crowded speculative regimes.",
            "volume_price",
            "Karpoff (1987), The relation between price changes and trading volume",
            2,
        ),
        FactorSpec(
            "liquidity_scaled_reversal",
            f"((Ref($close,5)/$close)-1)/(Mean($vwap*$volume,20)+1e-12)",
            "Equal price moves in low-dollar-volume assets imply larger economically relevant reversal exposure.",
            "liquidity_reversal",
            "Nagel (2012) and liquidity provision literature",
            2,
        ),
        # Round 3: momentum formation, residual/trend quality, and path geometry.
        FactorSpec(
            "momentum_60",
            "($close/Ref($close,60))-1",
            "Quarterly momentum captures slower institutional underreaction than one-month momentum.",
            "momentum",
            "Jegadeesh and Titman (1993); Moskowitz, Ooi and Pedersen (2012) time-series momentum",
            3,
        ),
        FactorSpec(
            "momentum_120",
            "($close/Ref($close,120))-1",
            "Six-month continuation is the canonical cross-sectional momentum formation horizon.",
            "momentum",
            "Jegadeesh and Titman (1993)",
            3,
        ),
        FactorSpec(
            "momentum_quality_60",
            f"(($close/Ref($close,60))-1)/(Std({RET},60)+1e-12)",
            "Risk-adjusted continuation is stronger when the path is not dominated by noise.",
            "trend_quality",
            "Novy-Marx (2012) quality momentum and Barroso/Santa-Clara risk-managed momentum literature",
            3,
        ),
        FactorSpec(
            "trend_significance_60",
            "(Slope($close,60)/$close)*Rsquare($close,60)",
            "A steep linear trend is informative only when the trend explains a large share of variance.",
            "trend_quality",
            "Time-series momentum plus regression R-squared trend-quality literature",
            3,
        ),
        FactorSpec(
            "residual_momentum_proxy_60",
            "(($close/Ref($close,60))-1)-((Slope($close,60)*60)/$close)",
            "Momentum unexplained by a smooth linear price trend proxies idiosyncratic continuation.",
            "residual_momentum",
            "Blitz, Huij and Martens (2011), Residual momentum",
            3,
        ),
        FactorSpec(
            "acceleration_20_60",
            "(($close/Ref($close,20))-1)-(($close/Ref($close,60))-1)",
            "Acceleration of recent versus medium-term returns separates strengthening from fading trends.",
            "momentum",
            "Momentum life-cycle and information diffusion literature",
            3,
        ),
        FactorSpec(
            "distance_52w_high",
            "$close/(Max($high,252)+1e-12)-1",
            "Distance from the 52-week high captures anchoring-induced underreaction.",
            "momentum",
            "George and Hwang (2004), The 52-Week High and Momentum Investing",
            3,
        ),
        FactorSpec(
            "reversal_60",
            "(Ref($close,60)/$close)-1",
            "Longer-horizon losers can outperform after over-extrapolation and forced deleveraging.",
            "reversal",
            "De Bondt and Thaler (1985) long-term overreaction literature",
            3,
        ),
        FactorSpec(
            "path_smoothness_20",
            f"Abs(($close/Ref($close,20))-1)/(Mean(Abs({RET}),20)+1e-12)",
            "Smooth paths reflect persistent informed demand while choppy paths reflect noise trading.",
            "trend_quality",
            "Frazzini, Israel and Moskowitz (2018) efficient-market path literature",
            3,
        ),
        FactorSpec(
            "weighted_momentum_5_20_60",
            "0.5*(($close/Ref($close,5))-1)+0.3*(($close/Ref($close,20))-1)+0.2*(($close/Ref($close,60))-1)",
            "Blending horizons reduces sensitivity to a single arbitrary formation window.",
            "momentum",
            "Novy-Marx (2012) and multi-horizon momentum literature",
            3,
        ),
        # Round 4: volatility, tail, and higher-moment factors.
        FactorSpec(
            "realized_kurt_20",
            f"Kurt({RET},20)",
            "Heavy-tailed recent return distributions proxy jump and crash exposure.",
            "tail_risk",
            "Realized higher-moment asset-pricing literature; Amaya, Christoffersen, Jacobs and Vasquez (2015)",
            4,
        ),
        FactorSpec(
            "vol_term_structure_5_60",
            f"Std({RET},5)/(Std({RET},60)+1e-12)",
            "A rise in short-horizon relative to baseline volatility marks regime deterioration.",
            "volatility",
            "Volatility term-structure and volatility timing literature",
            4,
        ),
        FactorSpec(
            "downside_vol_20",
            f"Std(Less({RET},0)*{RET},20)",
            "Downside semivariance is more relevant to investors than symmetric volatility.",
            "volatility",
            "Ang, Chen and Xing (2006) downside risk literature",
            4,
        ),
        FactorSpec(
            "upside_vol_20",
            f"Std(Greater({RET},0)*{RET},20)",
            "Upside volatility captures lottery demand and speculative participation.",
            "volatility",
            "Bali, Cakici and Whitelaw (2011) lottery-demand literature",
            4,
        ),
        FactorSpec(
            "down_up_vol_ratio_20",
            f"Std(Less({RET},0)*{RET},20)/(Std(Greater({RET},0)*{RET},20)+1e-12)",
            "Asymmetry between downside and upside risk separates crash-prone from speculative assets.",
            "tail_risk",
            "Semivariance and downside-risk asset-pricing literature",
            4,
        ),
        FactorSpec(
            "max_return_lottery_20",
            f"Max({RET},20)",
            "Large recent maximum daily returns attract lottery demand and predict subsequent underperformance.",
            "tail_risk",
            "Bali, Cakici and Whitelaw (2011), Maxing Out",
            4,
        ),
        FactorSpec(
            "min_return_tail_20",
            f"Min({RET},20)",
            "Recent severe negative jumps proxy crash exposure and forced risk reduction.",
            "tail_risk",
            "Tail-risk and crash-sensitive asset-pricing literature",
            4,
        ),
        FactorSpec(
            "tail_ratio_20",
            f"Quantile({RET},20,0.9)/(Abs(Quantile({RET},20,0.1))+1e-12)",
            "Upper-tail relative to lower-tail magnitude captures distributional asymmetry directly.",
            "tail_risk",
            "Higher-moment and tail-shape factor literature",
            4,
        ),
        FactorSpec(
            "range_vol_of_vol_20",
            "Std(($high-$low)/$close,20)",
            "Instability in intraday range captures changing uncertainty even when close volatility is stable.",
            "volatility",
            "Range-based volatility and vol-of-vol literature",
            4,
        ),
        FactorSpec(
            "vol_scaled_skew_20",
            f"Skew({RET},20)/(Std({RET},20)+1e-12)",
            "Skewness normalized by total volatility isolates shape rather than risk level.",
            "tail_risk",
            "Amaya et al. (2015) realized skewness literature",
            4,
        ),
        # Round 5: interactions, information arrival, and feedback-conditioned combinations.
        FactorSpec(
            "overnight_share_20",
            f"Mean(($open/Ref($close,1))-1,20)/(Mean(Abs({RET}),20)+1e-12)",
            "The signed share of performance realized overnight isolates non-retail/institutional information arrival.",
            "intraday_overnight",
            "Lou, Polk and Skouras (2019) overnight-versus-intraday literature",
            5,
        ),
        FactorSpec(
            "intraday_pressure_10",
            "Mean($open/$close,10)-1",
            "Repeated weak closes relative to opens reflect intraday selling pressure.",
            "intraday_overnight",
            "Intraday return persistence and tug-of-war literature",
            5,
        ),
        FactorSpec(
            "volume_weighted_momentum_20",
            f"Sum({RET}*$volume,20)/(Sum($volume,20)+1e-12)",
            "Returns occurring on high participation should carry more information than low-volume moves.",
            "volume_price",
            "Karpoff (1987) and volume-weighted return decomposition literature",
            5,
        ),
        FactorSpec(
            "signed_volume_pressure_20",
            f"Sum(Sign($close-Ref($close,1))*$volume,20)/(Sum($volume,20)+1e-12)",
            "Net signed volume flow measures directional participation independent of magnitude.",
            "volume_price",
            "Order-flow imbalance literature adapted to daily OHLCV",
            5,
        ),
        FactorSpec(
            "return_volume_change_corr_20",
            f"Corr({RET},($volume/(Ref($volume,1)+1e-12))-1,20)",
            "Positive feedback between returns and volume changes identifies speculative crowding.",
            "volume_price",
            "Karpoff (1987) and dynamic volume-return relation literature",
            5,
        ),
        FactorSpec(
            "trend_volume_confirmation_20",
            "(Slope($close,20)/$close)*Corr($close,$volume,20)",
            "Trends confirmed by expanding volume should be more persistent than unconfirmed trends.",
            "trend_quality",
            "Technical trend-confirmation literature recast in a cross-sectional statistical form",
            5,
        ),
        FactorSpec(
            "range_compression_breakout_20",
            "(($close/Ref($close,20))-1)/(Mean(($high-$low)/$close,20)+1e-12)",
            "Large move per unit of compressed range measures breakout intensity.",
            "trend_quality",
            "Volatility-compression breakout literature",
            5,
        ),
        FactorSpec(
            "vol_scaled_volume_shock",
            f"(Mean($volume,5)/(Mean($volume,60)+1e-12))/(Std({RET},20)+1e-12)",
            "Volume expansion without commensurate price volatility signals latent interest before movement.",
            "volume_price",
            "Attention/liquidity shock literature",
            5,
        ),
        FactorSpec(
            "overnight_gap_persistence_20",
            "Mean(Sign(($open/Ref($close,1))-1)*Sign(Ref((($open/Ref($close,1))-1),1)),20)",
            "Persistent same-sign overnight gaps reflect recurring information events rather than noise.",
            "intraday_overnight",
            "Overnight-return persistence literature",
            5,
        ),
        FactorSpec(
            "volume_momentum_divergence_20",
            "Corr($volume,($close/Ref($close,5))-1,20)",
            "Divergence or confirmation between volume and short momentum conditions continuation quality.",
            "volume_price",
            "Llorente et al. (2002) dynamic volume-return relation",
            5,
        ),
    ]
    if len(specs) != 50:
        raise AssertionError(f"catalog must contain exactly 50 factors, got {len(specs)}")
    return specs


def catalog_by_round() -> dict[int, list[FactorSpec]]:
    rounds: dict[int, list[FactorSpec]] = {i: [] for i in range(1, 6)}
    for spec in factor_catalog():
        rounds[spec.round_hint].append(spec)
    return rounds


def validate_unique_names(specs: Iterable[FactorSpec]) -> None:
    names = [s.name for s in specs]
    if len(names) != len(set(names)):
        raise ValueError("duplicate factor names in catalog")


def deterministic_mutation_catalog(count: int = 50) -> list[FactorSpec]:
    """Generate a deterministic, unbounded catalog of programmatic factor mutations.

    This is the zero-cost ``--llm-provider none`` proposal path.  It uses fixed
    OHLCV base hypotheses and deterministic mutation operators (smoothing,
    instability, volatility scaling, and volume interaction), ordered by a
    stable nested loop rather than randomness or wall-clock state.
    """
    if count <= 0:
        return []

    # Six base families and seven transforms yield 42 candidates per window.
    # Extend the horizon grid geometrically when a caller requests more rounds;
    # because new windows are appended, lower-round chunks remain stable.
    windows = [5, 10, 20, 40, 60, 120]
    required_windows = max(len(windows), (count + 41) // 42)
    while len(windows) < required_windows:
        windows.append(windows[-1] * 2)

    bases = []
    for window in windows:
        bases.extend(
            [
                ("momentum", window, f"($close/Ref($close,{window}))-1", "momentum"),
                ("reversal", window, f"(Ref($close,{window})/$close)-1", "reversal"),
                ("realized_vol", window, f"Std(({RET}),{window})", "volatility"),
                ("range_pct", window, f"Mean(($high-$low)/$close,{window})", "volatility"),
                ("volume_price_corr", window, f"Corr($close,$volume,{window})", "volume_price"),
                ("close_location", window, f"Mean(((($close-$low)-($high-$close))/($high-$low+1e-12)),{window})", "intraday_overnight"),
            ]
        )

    transforms = [
        ("raw", lambda expr, window: expr, "raw base signal"),
        ("smooth5", lambda expr, window: f"Mean({expr},5)", "five-session smoothed mutation"),
        ("smooth10", lambda expr, window: f"Mean({expr},10)", "ten-session smoothed mutation"),
        ("instab10", lambda expr, window: f"Std({expr},10)", "ten-session instability mutation"),
        ("instab20", lambda expr, window: f"Std({expr},20)", "twenty-session instability mutation"),
        (
            "voladj20",
            lambda expr, window: f"({expr})/(Std(({RET}),20)+1e-12)",
            "mutation scaled by twenty-session realized volatility",
        ),
        (
            "volinteract",
            lambda expr, window: f"({expr})*(Mean($volume,5)/(Mean($volume,60)+1e-12))",
            "mutation interacted with abnormal five-versus-sixty-session volume",
        ),
    ]

    specs: list[FactorSpec] = []
    seen: set[str] = set()
    for base_name, window, base_expr, family in bases:
        for transform_name, transform, description in transforms:
            expr = transform(base_expr, window)
            token = hashlib.sha1(expr.encode("utf-8")).hexdigest()[:8]
            name = f"det_{base_name}{window}_{transform_name}_{token}"
            if name in seen:
                continue
            seen.add(name)
            specs.append(
                FactorSpec(
                    name=name,
                    expression=expr,
                    hypothesis=(
                        f"Deterministic {description} of a {base_name} hypothesis at window {window}; "
                        "the mutation explores smoothness, instability, volatility scaling, or volume interaction "
                        "without model-generated discretionary choices."
                    ),
                    family=family,
                    source="programmatic deterministic expression mutation; zero-cost no-LLM generator",
                    round_hint=0,
                )
            )
            if len(specs) == count:
                return specs
    raise ValueError(f"deterministic mutation space exhausted before {count} factors")


def deterministic_factor_round(round_idx: int, factors_per_round: int = 10) -> list[FactorSpec]:
    """Return one deterministic chunk of the mutation catalog for a round."""
    if round_idx < 1:
        raise ValueError("round_idx is one-based")
    if factors_per_round < 1:
        raise ValueError("factors_per_round must be positive")
    catalog = deterministic_mutation_catalog(round_idx * factors_per_round)
    start = (round_idx - 1) * factors_per_round
    chunk = []
    for spec in catalog[start : round_idx * factors_per_round]:
        chunk.append(
            FactorSpec(
                name=spec.name,
                expression=spec.expression,
                hypothesis=spec.hypothesis,
                family=spec.family,
                source=spec.source,
                round_hint=round_idx,
            )
        )
    return chunk


# Reserved bounded constants for the repository-wide autonomous runner.  They
# are intentionally separate from the Qlib expression catalog above: the
# orchestrator may mutate only numeric assignments inside an EVOLVE-BLOCK.
# EVOLVE-BLOCK:START
MOMENTUM_LOOKBACK = 20
REVERSAL_LOOKBACK = 5
VOLATILITY_LOOKBACK = 20
FACTOR_MUTATION_INDEX = 0
# EVOLVE-BLOCK:END


def factor_parameters() -> dict[str, int]:
    return {
        "momentum_lookback": MOMENTUM_LOOKBACK,
        "reversal_lookback": REVERSAL_LOOKBACK,
        "volatility_lookback": VOLATILITY_LOOKBACK,
        "mutation_index": FACTOR_MUTATION_INDEX,
    }
