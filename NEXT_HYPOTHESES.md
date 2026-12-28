# Next Hypotheses

The auditor and autonomous loops append structured, root-cause-oriented hypotheses here. Entries are consumed by future vector research, Qlib factor-mining, allocation, and execution loops. Research and execution-microstructure queues remain separate.

## Qlib factor-model hypotheses

### 2026-12-16 validation-only remediation after corrected locked holdout (first pass superseded by annual-fold purge fix)

- Trigger: `holdout_rank_ic <= 0.02`.
- These iterations are post-holdout diagnostics for the next research loop; they did not alter the corrected locked-holdout evaluation.
- Iteration 1 `top30_pruning_stronger_regularization`: features=30, validation RankIC=0.0111, validation net Sharpe=0.3998; hypothesis: A smaller positive-importance feature set plus stronger leaf, child-sample, and L2 constraints should reduce validation overfitting.
- Iteration 2 `top20_pruning_conservative_balanced_ensemble`: features=20, validation RankIC=0.0138, validation net Sharpe=0.6385; hypothesis: A still smaller feature set with a balanced Ridge/LightGBM ensemble should reduce variance from nonlinear interaction chasing.

### 2026-12-16 validation-only remediation after corrected locked holdout

- Trigger: `holdout_rank_ic <= 0.02`.
- These iterations are post-holdout diagnostics for the next research loop; they did not alter the corrected locked-holdout evaluation.
- Iteration 1 `top30_pruning_stronger_regularization`: features=30, validation RankIC=0.0120, validation net Sharpe=0.5604; hypothesis: A smaller positive-importance feature set plus stronger leaf, child-sample, and L2 constraints should reduce validation overfitting.
- Iteration 2 `top20_pruning_conservative_balanced_ensemble`: features=20, validation RankIC=0.0142, validation net Sharpe=0.6148; hypothesis: A still smaller feature set with a balanced Ridge/LightGBM ensemble should reduce variance from nonlinear interaction chasing.

## Vector research: diagnosis of `v2-trial-036`

Frozen evidence, without rerunning the holdout:

- Validation Sharpe was 1.640 versus IS Sharpe 0.886, then locked Sharpe fell to -0.479, locked CAGR to -4.12%, and locked max drawdown to -8.73%. That validation-minus-IS gap is direct evidence of regime-sensitive selection rather than a robust edge.
- The winning parameter vector had 19 mutable degrees of freedom. Its dominant terms were medium-lookback momentum (`mom_lookback=86`, `w_momentum=0.341`) and AVWAP deviation (`w_avwap=1.073`), with additional trend, carry, regime, smoothing, concentration, and volatility-target controls. This is too much model complexity for a 23-month validation window.
- Although `top_n=6` suggested concentration, `smooth_span=5` exponentially smoothed target weights without truncating residual weights to zero. In frozen `signals_v2.parquet`, the candidate held an average of 19.94 nonzero positions out of 20 in both validation and locked windows. The intended top-N selection was therefore economically diluted into broad, stale exposure.
- Validation annual one-way target turnover was 23.05x. High turnover plus daily target-percent drift means the candidate was effectively a fast rotational portfolio; choppy or reversing 2025-2026 cross-asset leadership can repeatedly reverse entries after costs even when local parameter-neighbor Sharpe is stable.
- Local stability passed (worst drop 5.61%), but that test only checks small parameter perturbations inside the same historical regime. It does not protect against a conditional regime change in momentum/AVWAP leadership.
- Monte Carlo bust probability of 0.2% was fitted mostly to the same favorable return distribution and is not independent forward regime-risk evidence.

## Vector research: regions to avoid

1. Do not mutate or re-enter the high-degree-of-freedom `v2-trial-036` neighborhood: combined momentum/AVWAP/carry/regime/smoothing overlays with 15+ mutable parameters, daily rebalancing, or annual target turnover above roughly 10x.
2. Do not use exponential or rolling smoothing of sparse position memberships unless weights are explicitly truncated to zero after smoothing; verify realized nonzero breadth matches the intended `top_n` or structural sleeve count.
3. Do not interpret validation Sharpe much above IS Sharpe as evidence of robustness. Treat a large validation-IS Sharpe gap as a regime-overfitting warning even when the formal keep gate passes.
4. Do not use Monte Carlo bust probability as a substitute for regime-shift evidence.

## Vector research: priority hypotheses

1. Cross-asset trend plus cash/IEF canary: 3-8 low-dimensional momentum/trend parameters, monthly or semi-monthly sparse rebalance, explicit zero cash state when the canary is risk-off.
2. Low-turnover monthly inverse-volatility parity across liquid ETFs and crypto, with realized nonzero breadth constrained to the selected sleeve count.
3. Vol-targeted defensive parity using IEF/TLT/LQD/GLD only, with volatility targeting and a hard maximum gross exposure.
4. Add a breadth-consistency hostile audit that compares realized nonzero holdings with intended structural breadth before any candidate can be kept.
5. Add a turnover budget gate and report both target-change turnover and vectorbt drift-induced rebalance turnover before considering any daily-rebalanced candidate.

## Orchestrator priority queue: Nautilus execution hypotheses

1. **Reduce execution decay without increasing turnover.** Test passive limit-order placement at or inside the close-derived spread versus the current market-order implementation. Compare fill rate, turnover, ending equity, and Sharpe decay across all three friction cases.
2. **Make the dead-band adaptive.** Replace the fixed 0.06 winner with volatility-scaled or turnover-scaled dead-bands. Require monotonic stress degradation and log every trial to `EXPERIMENTS.jsonl`.
3. **Use non-empty upstream approved strategies when available.** If a real `03_auditor_skfolio/results/approved_strategies.json` artifact appears, validate parameter mapping and compare it against the fallback rather than assuming it is superior.
4. **Strengthen the overfitting audit.** The full auditor now uses CPCV/PBO; keep the lightweight execution-verifier proxy clearly labeled as a proxy and reconcile discrepancies.
5. **Expand risk-negative tests.** Add event-driven tests proving leverage and turnover caps cannot trap an existing position and that the daily-loss kill switch remains triggered after flattening.
6. **Separate signal latency from order latency.** Model one-bar signal staleness explicitly in the strategy adapter in addition to the existing order-insert latency stress case.
7. **Add alert delivery without committed credentials.** If alerting is needed, configure GitHub Actions notifications or another external secret manager; never commit Telegram/chat tokens.

## Auditor feedback— 2026-12-16T01:03:18Z

- **standalone_momentum_harness** (`B_multiple_testing_gate`): insufficient DSR after cumulative trial adjustment. Evidence: `DSR 0.914 below 0.950 after exact cumulative N_trials=41`. Next: Lower effective N_trials by pre-registering parameter grids and reuse frozen validation splits; marginal Sharpe is indistinguishable from repeated-search noise.
- **upstream_session1_signals** (`B_multiple_testing_gate`): in-sample to out-of-sample Sharpe decay. Evidence: `locked-holdout Sharpe retention -37.1% below 50% (selection-window Sharpe 1.11, locked holdout -0.41)`. Next: Shorten signal half-life or add regime-conditional exposure caps; the in-sample edge does not survive walk-forward deployment.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

### Machine-readable remediation directives

```json
[
  {
    "action": "reduce_turnover",
    "directive_id": "remediation_reduce_turnover",
    "evidence": {
      "dsr": 0.913936,
      "leakage_passed": true,
      "locked_holdout_sharpe": -0.411923,
      "n_trials": 41,
      "pbo": 0.285714,
      "retention_ratio": -0.371083,
      "selection_sharpe": 1.110056
    },
    "parameter_patch": {
      "max_weight_change_per_day": 0.1,
      "min_holding_days": 5,
      "smooth_span": 10,
      "turnover_penalty_bps": 10
    },
    "priority": 1,
    "rationale": "The selection-window edge does not survive cost-adjusted locked-holdout deployment; reduce trading intensity before adding alpha complexity.",
    "schema_version": 1,
    "success_criteria": {
      "annual_turnover_max": 12.0,
      "cost_adjusted_locked_holdout_sharpe_min": 0.0,
      "locked_holdout_retention_min": 0.5
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "add_regime_filter",
    "directive_id": "remediation_add_regime_filter",
    "evidence": {
      "dsr": 0.913936,
      "leakage_passed": true,
      "locked_holdout_sharpe": -0.411923,
      "n_trials": 41,
      "pbo": 0.285714,
      "retention_ratio": -0.371083,
      "selection_sharpe": 1.110056
    },
    "parameter_patch": {
      "regime_strength": 0.85,
      "regime_vol_cap": 0.3,
      "regime_window": 100,
      "risk_off_max_gross": 0.5
    },
    "priority": 2,
    "rationale": "The failure is concentrated in walk-forward deployment, so exposure must contract in high-volatility or downtrend regimes instead of relying on static beta.",
    "schema_version": 1,
    "success_criteria": {
      "crisis_2022_sharpe_min": -1.0,
      "locked_holdout_retention_min": 0.5,
      "max_drawdown_max": 0.15
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "cut_feature_count",
    "directive_id": "remediation_cut_feature_count",
    "evidence": {
      "dsr": 0.913936,
      "leakage_passed": true,
      "locked_holdout_sharpe": -0.411923,
      "n_trials": 41,
      "pbo": 0.285714,
      "retention_ratio": -0.371083,
      "selection_sharpe": 1.110056
    },
    "parameter_patch": {
      "active_feature_count_max": 3,
      "freeze_feature_set": [
        "momentum",
        "trend",
        "avwap"
      ],
      "pre_register_parameter_grid": true,
      "w_carry": 0.0,
      "w_reversal": 0.0
    },
    "priority": 3,
    "rationale": "Exact cumulative trial count is high relative to the evidence; shrinking and pre-registering the feature/search space reduces multiple-testing noise before the next holdout run.",
    "schema_version": 1,
    "success_criteria": {
      "dsr_min": 0.95,
      "locked_holdout_retention_min": 0.5,
      "n_trials_increment_max": 5,
      "pbo_max": 0.3
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  }
]
```

## Auditor feedback — 2026-12-16T01:18:03Z

- **standalone_momentum_harness** (`B_multiple_testing_gate`): insufficient DSR after cumulative trial adjustment. Evidence: `DSR 0.914 below 0.950 after exact cumulative N_trials=41`. Next: Lower effective N_trials by pre-registering parameter grids and reuse frozen validation splits; marginal Sharpe is indistinguishable from repeated-search noise.
- **upstream_session1_signals** (`B_multiple_testing_gate`): in-sample to out-of-sample Sharpe decay. Evidence: `locked-holdout Sharpe retention -37.1% below 50% (selection-window Sharpe 1.11, locked holdout -0.41)`. Next: Shorten signal half-life or add regime-conditional exposure caps; the in-sample edge does not survive walk-forward deployment.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

### Machine-readable remediation directives

```json
[
  {
    "action": "reduce_turnover",
    "directive_id": "remediation_reduce_turnover",
    "evidence": {
      "dsr": 0.913936,
      "leakage_passed": true,
      "locked_holdout_sharpe": -0.411923,
      "n_trials": 41,
      "pbo": 0.285714,
      "retention_ratio": -0.371083,
      "selection_sharpe": 1.110056
    },
    "parameter_patch": {
      "max_weight_change_per_day": 0.1,
      "min_holding_days": 5,
      "smooth_span": 10,
      "turnover_penalty_bps": 10
    },
    "priority": 1,
    "rationale": "The selection-window edge does not survive cost-adjusted locked-holdout deployment; reduce trading intensity before adding alpha complexity.",
    "schema_version": 1,
    "success_criteria": {
      "annual_turnover_max": 12.0,
      "cost_adjusted_locked_holdout_sharpe_min": 0.0,
      "locked_holdout_retention_min": 0.5
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "add_regime_filter",
    "directive_id": "remediation_add_regime_filter",
    "evidence": {
      "dsr": 0.913936,
      "leakage_passed": true,
      "locked_holdout_sharpe": -0.411923,
      "n_trials": 41,
      "pbo": 0.285714,
      "retention_ratio": -0.371083,
      "selection_sharpe": 1.110056
    },
    "parameter_patch": {
      "regime_strength": 0.85,
      "regime_vol_cap": 0.3,
      "regime_window": 100,
      "risk_off_max_gross": 0.5
    },
    "priority": 2,
    "rationale": "The failure is concentrated in walk-forward deployment, so exposure must contract in high-volatility or downtrend regimes instead of relying on static beta.",
    "schema_version": 1,
    "success_criteria": {
      "crisis_2022_sharpe_min": -1.0,
      "locked_holdout_retention_min": 0.5,
      "max_drawdown_max": 0.15
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "cut_feature_count",
    "directive_id": "remediation_cut_feature_count",
    "evidence": {
      "dsr": 0.913936,
      "leakage_passed": true,
      "locked_holdout_sharpe": -0.411923,
      "n_trials": 41,
      "pbo": 0.285714,
      "retention_ratio": -0.371083,
      "selection_sharpe": 1.110056
    },
    "parameter_patch": {
      "active_feature_count_max": 3,
      "freeze_feature_set": [
        "momentum",
        "trend",
        "avwap"
      ],
      "pre_register_parameter_grid": true,
      "w_carry": 0.0,
      "w_reversal": 0.0
    },
    "priority": 3,
    "rationale": "Exact cumulative trial count is high relative to the evidence; shrinking and pre-registering the feature/search space reduces multiple-testing noise before the next holdout run.",
    "schema_version": 1,
    "success_criteria": {
      "dsr_min": 0.95,
      "locked_holdout_retention_min": 0.5,
      "n_trials_increment_max": 5,
      "pbo_max": 0.3
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  }
]
```

## Auditor feedback — 2026-12-16T01:19:41Z

- **standalone_momentum_harness** (`B_multiple_testing_gate`): insufficient DSR after cumulative trial adjustment. Evidence: `DSR 0.914 below 0.950 after exact cumulative N_trials=41`. Next: Lower effective N_trials by pre-registering parameter grids and reuse frozen validation splits; marginal Sharpe is indistinguishable from repeated-search noise.
- **upstream_session1_signals** (`B_multiple_testing_gate`): in-sample to out-of-sample Sharpe decay. Evidence: `locked-holdout Sharpe retention -37.1% below 50% (selection-window Sharpe 1.11, locked holdout -0.41)`. Next: Shorten signal half-life or add regime-conditional exposure caps; the in-sample edge does not survive walk-forward deployment.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

### Machine-readable remediation directives

```json
[
  {
    "action": "reduce_turnover",
    "directive_id": "remediation_reduce_turnover",
    "evidence": {
      "dsr": 0.913936,
      "leakage_passed": true,
      "locked_holdout_sharpe": -0.411923,
      "n_trials": 41,
      "pbo": 0.285714,
      "retention_ratio": -0.371083,
      "selection_sharpe": 1.110056
    },
    "parameter_patch": {
      "max_weight_change_per_day": 0.1,
      "min_holding_days": 5,
      "smooth_span": 10,
      "turnover_penalty_bps": 10
    },
    "priority": 1,
    "rationale": "The selection-window edge does not survive cost-adjusted locked-holdout deployment; reduce trading intensity before adding alpha complexity.",
    "schema_version": 1,
    "success_criteria": {
      "annual_turnover_max": 12.0,
      "cost_adjusted_locked_holdout_sharpe_min": 0.0,
      "locked_holdout_retention_min": 0.5
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "add_regime_filter",
    "directive_id": "remediation_add_regime_filter",
    "evidence": {
      "dsr": 0.913936,
      "leakage_passed": true,
      "locked_holdout_sharpe": -0.411923,
      "n_trials": 41,
      "pbo": 0.285714,
      "retention_ratio": -0.371083,
      "selection_sharpe": 1.110056
    },
    "parameter_patch": {
      "regime_strength": 0.85,
      "regime_vol_cap": 0.3,
      "regime_window": 100,
      "risk_off_max_gross": 0.5
    },
    "priority": 2,
    "rationale": "The failure is concentrated in walk-forward deployment, so exposure must contract in high-volatility or downtrend regimes instead of relying on static beta.",
    "schema_version": 1,
    "success_criteria": {
      "crisis_2022_sharpe_min": -1.0,
      "locked_holdout_retention_min": 0.5,
      "max_drawdown_max": 0.15
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "cut_feature_count",
    "directive_id": "remediation_cut_feature_count",
    "evidence": {
      "dsr": 0.913936,
      "leakage_passed": true,
      "locked_holdout_sharpe": -0.411923,
      "n_trials": 41,
      "pbo": 0.285714,
      "retention_ratio": -0.371083,
      "selection_sharpe": 1.110056
    },
    "parameter_patch": {
      "active_feature_count_max": 3,
      "freeze_feature_set": [
        "momentum",
        "trend",
        "avwap"
      ],
      "pre_register_parameter_grid": true,
      "w_carry": 0.0,
      "w_reversal": 0.0
    },
    "priority": 3,
    "rationale": "Exact cumulative trial count is high relative to the evidence; shrinking and pre-registering the feature/search space reduces multiple-testing noise before the next holdout run.",
    "schema_version": 1,
    "success_criteria": {
      "dsr_min": 0.95,
      "locked_holdout_retention_min": 0.5,
      "n_trials_increment_max": 5,
      "pbo_max": 0.3
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  }
]
```

## Auditor feedback — 2026-12-18T03:47:09Z

- **standalone_momentum_harness** (`B_multiple_testing_gate`): insufficient DSR after cumulative trial adjustment. Evidence: `DSR 0.0692 < 0.950 (n_trials=56)`. Next: Lower effective N_trials by pre-registering parameter grids and reuse frozen validation splits; marginal Sharpe is indistinguishable from repeated-search noise.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

### Machine-readable remediation directives

```json
[
  {
    "action": "reduce_turnover",
    "directive_id": "remediation_reduce_turnover",
    "evidence": {
      "dsr": 0.069152,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 56,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "max_weight_change_per_day": 0.1,
      "min_holding_days": 5,
      "smooth_span": 10,
      "turnover_penalty_bps": 10
    },
    "priority": 1,
    "rationale": "The selection-window edge does not survive cost-adjusted locked-holdout deployment; reduce trading intensity before adding alpha complexity.",
    "schema_version": 1,
    "success_criteria": {
      "annual_turnover_max": 12.0,
      "cost_adjusted_locked_holdout_sharpe_min": 0.0,
      "locked_holdout_retention_min": 0.5
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "add_regime_filter",
    "directive_id": "remediation_add_regime_filter",
    "evidence": {
      "dsr": 0.069152,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 56,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "regime_strength": 0.85,
      "regime_vol_cap": 0.3,
      "regime_window": 100,
      "risk_off_max_gross": 0.5
    },
    "priority": 2,
    "rationale": "The failure is concentrated in walk-forward deployment, so exposure must contract in high-volatility or downtrend regimes instead of relying on static beta.",
    "schema_version": 1,
    "success_criteria": {
      "crisis_2022_sharpe_min": -1.0,
      "locked_holdout_retention_min": 0.5,
      "max_drawdown_max": 0.15
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "cut_feature_count",
    "directive_id": "remediation_cut_feature_count",
    "evidence": {
      "dsr": 0.069152,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 56,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "active_feature_count_max": 3,
      "freeze_feature_set": [
        "momentum",
        "trend",
        "avwap"
      ],
      "pre_register_parameter_grid": true,
      "w_carry": 0.0,
      "w_reversal": 0.0
    },
    "priority": 3,
    "rationale": "Exact cumulative trial count is high relative to the evidence; shrinking and pre-registering the feature/search space reduces multiple-testing noise before the next holdout run.",
    "schema_version": 1,
    "success_criteria": {
      "dsr_min": 0.95,
      "locked_holdout_retention_min": 0.5,
      "n_trials_increment_max": 5,
      "pbo_max": 0.3
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  }
]
```

## Auditor feedback — 2026-12-18T10:41:43Z

- **standalone_momentum_harness** (`B_multiple_testing_gate`): insufficient DSR after cumulative trial adjustment. Evidence: `DSR 0.0649 < 0.950 (n_trials=61)`. Next: Lower effective N_trials by pre-registering parameter grids and reuse frozen validation splits; marginal Sharpe is indistinguishable from repeated-search noise.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

### Machine-readable remediation directives

```json
[
  {
    "action": "reduce_turnover",
    "directive_id": "remediation_reduce_turnover",
    "evidence": {
      "dsr": 0.064876,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 61,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "max_weight_change_per_day": 0.1,
      "min_holding_days": 5,
      "smooth_span": 10,
      "turnover_penalty_bps": 10
    },
    "priority": 1,
    "rationale": "The selection-window edge does not survive cost-adjusted locked-holdout deployment; reduce trading intensity before adding alpha complexity.",
    "schema_version": 1,
    "success_criteria": {
      "annual_turnover_max": 12.0,
      "cost_adjusted_locked_holdout_sharpe_min": 0.0,
      "locked_holdout_retention_min": 0.5
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "add_regime_filter",
    "directive_id": "remediation_add_regime_filter",
    "evidence": {
      "dsr": 0.064876,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 61,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "regime_strength": 0.85,
      "regime_vol_cap": 0.3,
      "regime_window": 100,
      "risk_off_max_gross": 0.5
    },
    "priority": 2,
    "rationale": "The failure is concentrated in walk-forward deployment, so exposure must contract in high-volatility or downtrend regimes instead of relying on static beta.",
    "schema_version": 1,
    "success_criteria": {
      "crisis_2022_sharpe_min": -1.0,
      "locked_holdout_retention_min": 0.5,
      "max_drawdown_max": 0.15
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "cut_feature_count",
    "directive_id": "remediation_cut_feature_count",
    "evidence": {
      "dsr": 0.064876,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 61,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "active_feature_count_max": 3,
      "freeze_feature_set": [
        "momentum",
        "trend",
        "avwap"
      ],
      "pre_register_parameter_grid": true,
      "w_carry": 0.0,
      "w_reversal": 0.0
    },
    "priority": 3,
    "rationale": "Exact cumulative trial count is high relative to the evidence; shrinking and pre-registering the feature/search space reduces multiple-testing noise before the next holdout run.",
    "schema_version": 1,
    "success_criteria": {
      "dsr_min": 0.95,
      "locked_holdout_retention_min": 0.5,
      "n_trials_increment_max": 5,
      "pbo_max": 0.3
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  }
]
```

## Auditor feedback — 2026-12-18T12:12:36Z

- **standalone_momentum_harness** (`B_multiple_testing_gate`): insufficient DSR after cumulative trial adjustment. Evidence: `DSR 0.0612 < 0.950 (n_trials=66)`. Next: Lower effective N_trials by pre-registering parameter grids and reuse frozen validation splits; marginal Sharpe is indistinguishable from repeated-search noise.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

### Machine-readable remediation directives

```json
[
  {
    "action": "reduce_turnover",
    "directive_id": "remediation_reduce_turnover",
    "evidence": {
      "dsr": 0.06116,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 66,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "max_weight_change_per_day": 0.1,
      "min_holding_days": 5,
      "smooth_span": 10,
      "turnover_penalty_bps": 10
    },
    "priority": 1,
    "rationale": "The selection-window edge does not survive cost-adjusted locked-holdout deployment; reduce trading intensity before adding alpha complexity.",
    "schema_version": 1,
    "success_criteria": {
      "annual_turnover_max": 12.0,
      "cost_adjusted_locked_holdout_sharpe_min": 0.0,
      "locked_holdout_retention_min": 0.5
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "add_regime_filter",
    "directive_id": "remediation_add_regime_filter",
    "evidence": {
      "dsr": 0.06116,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 66,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "regime_strength": 0.85,
      "regime_vol_cap": 0.3,
      "regime_window": 100,
      "risk_off_max_gross": 0.5
    },
    "priority": 2,
    "rationale": "The failure is concentrated in walk-forward deployment, so exposure must contract in high-volatility or downtrend regimes instead of relying on static beta.",
    "schema_version": 1,
    "success_criteria": {
      "crisis_2022_sharpe_min": -1.0,
      "locked_holdout_retention_min": 0.5,
      "max_drawdown_max": 0.15
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "cut_feature_count",
    "directive_id": "remediation_cut_feature_count",
    "evidence": {
      "dsr": 0.06116,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 66,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "active_feature_count_max": 3,
      "freeze_feature_set": [
        "momentum",
        "trend",
        "avwap"
      ],
      "pre_register_parameter_grid": true,
      "w_carry": 0.0,
      "w_reversal": 0.0
    },
    "priority": 3,
    "rationale": "Exact cumulative trial count is high relative to the evidence; shrinking and pre-registering the feature/search space reduces multiple-testing noise before the next holdout run.",
    "schema_version": 1,
    "success_criteria": {
      "dsr_min": 0.95,
      "locked_holdout_retention_min": 0.5,
      "n_trials_increment_max": 5,
      "pbo_max": 0.3
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  }
]
```

## Auditor feedback — 2026-12-18T13:43:50Z

- **standalone_momentum_harness** (`B_multiple_testing_gate`): insufficient DSR after cumulative trial adjustment. Evidence: `DSR 0.0550 < 0.950 (n_trials=76)`. Next: Lower effective N_trials by pre-registering parameter grids and reuse frozen validation splits; marginal Sharpe is indistinguishable from repeated-search noise.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

### Machine-readable remediation directives

```json
[
  {
    "action": "reduce_turnover",
    "directive_id": "remediation_reduce_turnover",
    "evidence": {
      "dsr": 0.055004,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 76,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "max_weight_change_per_day": 0.1,
      "min_holding_days": 5,
      "smooth_span": 10,
      "turnover_penalty_bps": 10
    },
    "priority": 1,
    "rationale": "The selection-window edge does not survive cost-adjusted locked-holdout deployment; reduce trading intensity before adding alpha complexity.",
    "schema_version": 1,
    "success_criteria": {
      "annual_turnover_max": 12.0,
      "cost_adjusted_locked_holdout_sharpe_min": 0.0,
      "locked_holdout_retention_min": 0.5
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "add_regime_filter",
    "directive_id": "remediation_add_regime_filter",
    "evidence": {
      "dsr": 0.055004,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 76,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "regime_strength": 0.85,
      "regime_vol_cap": 0.3,
      "regime_window": 100,
      "risk_off_max_gross": 0.5
    },
    "priority": 2,
    "rationale": "The failure is concentrated in walk-forward deployment, so exposure must contract in high-volatility or downtrend regimes instead of relying on static beta.",
    "schema_version": 1,
    "success_criteria": {
      "crisis_2022_sharpe_min": -1.0,
      "locked_holdout_retention_min": 0.5,
      "max_drawdown_max": 0.15
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "cut_feature_count",
    "directive_id": "remediation_cut_feature_count",
    "evidence": {
      "dsr": 0.055004,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 76,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "active_feature_count_max": 3,
      "freeze_feature_set": [
        "momentum",
        "trend",
        "avwap"
      ],
      "pre_register_parameter_grid": true,
      "w_carry": 0.0,
      "w_reversal": 0.0
    },
    "priority": 3,
    "rationale": "Exact cumulative trial count is high relative to the evidence; shrinking and pre-registering the feature/search space reduces multiple-testing noise before the next holdout run.",
    "schema_version": 1,
    "success_criteria": {
      "dsr_min": 0.95,
      "locked_holdout_retention_min": 0.5,
      "n_trials_increment_max": 5,
      "pbo_max": 0.3
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  }
]
```

## Auditor feedback — 2026-12-18T13:44:07Z

- **standalone_momentum_harness** (`B_multiple_testing_gate`): insufficient DSR after cumulative trial adjustment. Evidence: `DSR 0.0725 < 0.950 (n_trials=76)`. Next: Lower effective N_trials by pre-registering parameter grids and reuse frozen validation splits; marginal Sharpe is indistinguishable from repeated-search noise.
- **audited_strategy** (`B_multiple_testing_gate`): multiple-testing/overfit failure across CPCV paths. Evidence: `PBO 1.0000 > 0.300`. Next: Reduce hypothesis fragmentation and regime concentration; require stable factor exposure across CPCV recombined paths before increasing trial count.
- **upstream_session1_signals** (`B_multiple_testing_gate`): in-sample to out-of-sample Sharpe decay. Evidence: `locked-holdout retention 46.01% < 50%`. Next: Shorten signal half-life or add regime-conditional exposure caps; the in-sample edge does not survive walk-forward deployment.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

### Machine-readable remediation directives

```json
[
  {
    "action": "reduce_turnover",
    "directive_id": "remediation_reduce_turnover",
    "evidence": {
      "dsr": 0.072512,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.692707,
      "n_trials": 76,
      "pbo": 1.0,
      "retention_ratio": 0.460099,
      "selection_sharpe": 1.505559
    },
    "parameter_patch": {
      "max_weight_change_per_day": 0.1,
      "min_holding_days": 5,
      "smooth_span": 10,
      "turnover_penalty_bps": 10
    },
    "priority": 1,
    "rationale": "The selection-window edge does not survive cost-adjusted locked-holdout deployment; reduce trading intensity before adding alpha complexity.",
    "schema_version": 1,
    "success_criteria": {
      "annual_turnover_max": 12.0,
      "cost_adjusted_locked_holdout_sharpe_min": 0.0,
      "locked_holdout_retention_min": 0.5
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "add_regime_filter",
    "directive_id": "remediation_add_regime_filter",
    "evidence": {
      "dsr": 0.072512,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.692707,
      "n_trials": 76,
      "pbo": 1.0,
      "retention_ratio": 0.460099,
      "selection_sharpe": 1.505559
    },
    "parameter_patch": {
      "regime_strength": 0.85,
      "regime_vol_cap": 0.3,
      "regime_window": 100,
      "risk_off_max_gross": 0.5
    },
    "priority": 2,
    "rationale": "The failure is concentrated in walk-forward deployment, so exposure must contract in high-volatility or downtrend regimes instead of relying on static beta.",
    "schema_version": 1,
    "success_criteria": {
      "crisis_2022_sharpe_min": -1.0,
      "locked_holdout_retention_min": 0.5,
      "max_drawdown_max": 0.15
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "cut_feature_count",
    "directive_id": "remediation_cut_feature_count",
    "evidence": {
      "dsr": 0.072512,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.692707,
      "n_trials": 76,
      "pbo": 1.0,
      "retention_ratio": 0.460099,
      "selection_sharpe": 1.505559
    },
    "parameter_patch": {
      "active_feature_count_max": 3,
      "freeze_feature_set": [
        "momentum",
        "trend",
        "avwap"
      ],
      "pre_register_parameter_grid": true,
      "w_carry": 0.0,
      "w_reversal": 0.0
    },
    "priority": 3,
    "rationale": "Exact cumulative trial count is high relative to the evidence; shrinking and pre-registering the feature/search space reduces multiple-testing noise before the next holdout run.",
    "schema_version": 1,
    "success_criteria": {
      "dsr_min": 0.95,
      "locked_holdout_retention_min": 0.5,
      "n_trials_increment_max": 5,
      "pbo_max": 0.3
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  }
]
```

## Auditor feedback — 2026-12-21T01:03:52Z

- **standalone_momentum_harness** (`B_multiple_testing_gate`): insufficient DSR after cumulative trial adjustment. Evidence: `DSR 0.0524 < 0.950 (n_trials=81)`. Next: Lower effective N_trials by pre-registering parameter grids and reuse frozen validation splits; marginal Sharpe is indistinguishable from repeated-search noise.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

### Machine-readable remediation directives

```json
[
  {
    "action": "reduce_turnover",
    "directive_id": "remediation_reduce_turnover",
    "evidence": {
      "dsr": 0.052421,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 81,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "max_weight_change_per_day": 0.1,
      "min_holding_days": 5,
      "smooth_span": 10,
      "turnover_penalty_bps": 10
    },
    "priority": 1,
    "rationale": "The selection-window edge does not survive cost-adjusted locked-holdout deployment; reduce trading intensity before adding alpha complexity.",
    "schema_version": 1,
    "success_criteria": {
      "annual_turnover_max": 12.0,
      "cost_adjusted_locked_holdout_sharpe_min": 0.0,
      "locked_holdout_retention_min": 0.5
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "add_regime_filter",
    "directive_id": "remediation_add_regime_filter",
    "evidence": {
      "dsr": 0.052421,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 81,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "regime_strength": 0.85,
      "regime_vol_cap": 0.3,
      "regime_window": 100,
      "risk_off_max_gross": 0.5
    },
    "priority": 2,
    "rationale": "The failure is concentrated in walk-forward deployment, so exposure must contract in high-volatility or downtrend regimes instead of relying on static beta.",
    "schema_version": 1,
    "success_criteria": {
      "crisis_2022_sharpe_min": -1.0,
      "locked_holdout_retention_min": 0.5,
      "max_drawdown_max": 0.15
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "cut_feature_count",
    "directive_id": "remediation_cut_feature_count",
    "evidence": {
      "dsr": 0.052421,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 81,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "active_feature_count_max": 3,
      "freeze_feature_set": [
        "momentum",
        "trend",
        "avwap"
      ],
      "pre_register_parameter_grid": true,
      "w_carry": 0.0,
      "w_reversal": 0.0
    },
    "priority": 3,
    "rationale": "Exact cumulative trial count is high relative to the evidence; shrinking and pre-registering the feature/search space reduces multiple-testing noise before the next holdout run.",
    "schema_version": 1,
    "success_criteria": {
      "dsr_min": 0.95,
      "locked_holdout_retention_min": 0.5,
      "n_trials_increment_max": 5,
      "pbo_max": 0.3
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  }
]
```

## Auditor feedback — 2026-12-21T01:04:08Z

- **standalone_momentum_harness** (`B_multiple_testing_gate`): insufficient DSR after cumulative trial adjustment. Evidence: `DSR 0.0694 < 0.950 (n_trials=81)`. Next: Lower effective N_trials by pre-registering parameter grids and reuse frozen validation splits; marginal Sharpe is indistinguishable from repeated-search noise.
- **audited_strategy** (`B_multiple_testing_gate`): multiple-testing/overfit failure across CPCV paths. Evidence: `PBO 1.0000 > 0.300`. Next: Reduce hypothesis fragmentation and regime concentration; require stable factor exposure across CPCV recombined paths before increasing trial count.
- **upstream_session1_signals** (`B_multiple_testing_gate`): in-sample to out-of-sample Sharpe decay. Evidence: `locked-holdout retention 46.01% < 50%`. Next: Shorten signal half-life or add regime-conditional exposure caps; the in-sample edge does not survive walk-forward deployment.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

### Machine-readable remediation directives

```json
[
  {
    "action": "reduce_turnover",
    "directive_id": "remediation_reduce_turnover",
    "evidence": {
      "dsr": 0.069382,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.692704,
      "n_trials": 81,
      "pbo": 1.0,
      "retention_ratio": 0.460098,
      "selection_sharpe": 1.505559
    },
    "parameter_patch": {
      "max_weight_change_per_day": 0.1,
      "min_holding_days": 5,
      "smooth_span": 10,
      "turnover_penalty_bps": 10
    },
    "priority": 1,
    "rationale": "The selection-window edge does not survive cost-adjusted locked-holdout deployment; reduce trading intensity before adding alpha complexity.",
    "schema_version": 1,
    "success_criteria": {
      "annual_turnover_max": 12.0,
      "cost_adjusted_locked_holdout_sharpe_min": 0.0,
      "locked_holdout_retention_min": 0.5
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "add_regime_filter",
    "directive_id": "remediation_add_regime_filter",
    "evidence": {
      "dsr": 0.069382,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.692704,
      "n_trials": 81,
      "pbo": 1.0,
      "retention_ratio": 0.460098,
      "selection_sharpe": 1.505559
    },
    "parameter_patch": {
      "regime_strength": 0.85,
      "regime_vol_cap": 0.3,
      "regime_window": 100,
      "risk_off_max_gross": 0.5
    },
    "priority": 2,
    "rationale": "The failure is concentrated in walk-forward deployment, so exposure must contract in high-volatility or downtrend regimes instead of relying on static beta.",
    "schema_version": 1,
    "success_criteria": {
      "crisis_2022_sharpe_min": -1.0,
      "locked_holdout_retention_min": 0.5,
      "max_drawdown_max": 0.15
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "cut_feature_count",
    "directive_id": "remediation_cut_feature_count",
    "evidence": {
      "dsr": 0.069382,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.692704,
      "n_trials": 81,
      "pbo": 1.0,
      "retention_ratio": 0.460098,
      "selection_sharpe": 1.505559
    },
    "parameter_patch": {
      "active_feature_count_max": 3,
      "freeze_feature_set": [
        "momentum",
        "trend",
        "avwap"
      ],
      "pre_register_parameter_grid": true,
      "w_carry": 0.0,
      "w_reversal": 0.0
    },
    "priority": 3,
    "rationale": "Exact cumulative trial count is high relative to the evidence; shrinking and pre-registering the feature/search space reduces multiple-testing noise before the next holdout run.",
    "schema_version": 1,
    "success_criteria": {
      "dsr_min": 0.95,
      "locked_holdout_retention_min": 0.5,
      "n_trials_increment_max": 5,
      "pbo_max": 0.3
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  }
]
```

## Auditor feedback — 2026-12-28T02:03:23Z

- **standalone_momentum_harness** (`B_multiple_testing_gate`): insufficient DSR after cumulative trial adjustment. Evidence: `DSR 0.0501 < 0.950 (n_trials=86)`. Next: Lower effective N_trials by pre-registering parameter grids and reuse frozen validation splits; marginal Sharpe is indistinguishable from repeated-search noise.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

### Machine-readable remediation directives

```json
[
  {
    "action": "reduce_turnover",
    "directive_id": "remediation_reduce_turnover",
    "evidence": {
      "dsr": 0.050098,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 86,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "max_weight_change_per_day": 0.1,
      "min_holding_days": 5,
      "smooth_span": 10,
      "turnover_penalty_bps": 10
    },
    "priority": 1,
    "rationale": "The selection-window edge does not survive cost-adjusted locked-holdout deployment; reduce trading intensity before adding alpha complexity.",
    "schema_version": 1,
    "success_criteria": {
      "annual_turnover_max": 12.0,
      "cost_adjusted_locked_holdout_sharpe_min": 0.0,
      "locked_holdout_retention_min": 0.5
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "add_regime_filter",
    "directive_id": "remediation_add_regime_filter",
    "evidence": {
      "dsr": 0.050098,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 86,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "regime_strength": 0.85,
      "regime_vol_cap": 0.3,
      "regime_window": 100,
      "risk_off_max_gross": 0.5
    },
    "priority": 2,
    "rationale": "The failure is concentrated in walk-forward deployment, so exposure must contract in high-volatility or downtrend regimes instead of relying on static beta.",
    "schema_version": 1,
    "success_criteria": {
      "crisis_2022_sharpe_min": -1.0,
      "locked_holdout_retention_min": 0.5,
      "max_drawdown_max": 0.15
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "cut_feature_count",
    "directive_id": "remediation_cut_feature_count",
    "evidence": {
      "dsr": 0.050098,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.621052,
      "n_trials": 86,
      "pbo": 0.0,
      "retention_ratio": 1.294932,
      "selection_sharpe": 0.479602
    },
    "parameter_patch": {
      "active_feature_count_max": 3,
      "freeze_feature_set": [
        "momentum",
        "trend",
        "avwap"
      ],
      "pre_register_parameter_grid": true,
      "w_carry": 0.0,
      "w_reversal": 0.0
    },
    "priority": 3,
    "rationale": "Exact cumulative trial count is high relative to the evidence; shrinking and pre-registering the feature/search space reduces multiple-testing noise before the next holdout run.",
    "schema_version": 1,
    "success_criteria": {
      "dsr_min": 0.95,
      "locked_holdout_retention_min": 0.5,
      "n_trials_increment_max": 5,
      "pbo_max": 0.3
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  }
]
```

## Auditor feedback — 2026-12-28T02:03:51Z

- **standalone_momentum_harness** (`B_multiple_testing_gate`): insufficient DSR after cumulative trial adjustment. Evidence: `DSR 0.0666 < 0.950 (n_trials=86)`. Next: Lower effective N_trials by pre-registering parameter grids and reuse frozen validation splits; marginal Sharpe is indistinguishable from repeated-search noise.
- **audited_strategy** (`B_multiple_testing_gate`): multiple-testing/overfit failure across CPCV paths. Evidence: `PBO 1.0000 > 0.300`. Next: Reduce hypothesis fragmentation and regime concentration; require stable factor exposure across CPCV recombined paths before increasing trial count.
- **upstream_session1_signals** (`B_multiple_testing_gate`): in-sample to out-of-sample Sharpe decay. Evidence: `locked-holdout retention 46.01% < 50%`. Next: Shorten signal half-life or add regime-conditional exposure caps; the in-sample edge does not survive walk-forward deployment.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

### Machine-readable remediation directives

```json
[
  {
    "action": "reduce_turnover",
    "directive_id": "remediation_reduce_turnover",
    "evidence": {
      "dsr": 0.066557,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.692704,
      "n_trials": 86,
      "pbo": 1.0,
      "retention_ratio": 0.460098,
      "selection_sharpe": 1.505556
    },
    "parameter_patch": {
      "max_weight_change_per_day": 0.1,
      "min_holding_days": 5,
      "smooth_span": 10,
      "turnover_penalty_bps": 10
    },
    "priority": 1,
    "rationale": "The selection-window edge does not survive cost-adjusted locked-holdout deployment; reduce trading intensity before adding alpha complexity.",
    "schema_version": 1,
    "success_criteria": {
      "annual_turnover_max": 12.0,
      "cost_adjusted_locked_holdout_sharpe_min": 0.0,
      "locked_holdout_retention_min": 0.5
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "add_regime_filter",
    "directive_id": "remediation_add_regime_filter",
    "evidence": {
      "dsr": 0.066557,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.692704,
      "n_trials": 86,
      "pbo": 1.0,
      "retention_ratio": 0.460098,
      "selection_sharpe": 1.505556
    },
    "parameter_patch": {
      "regime_strength": 0.85,
      "regime_vol_cap": 0.3,
      "regime_window": 100,
      "risk_off_max_gross": 0.5
    },
    "priority": 2,
    "rationale": "The failure is concentrated in walk-forward deployment, so exposure must contract in high-volatility or downtrend regimes instead of relying on static beta.",
    "schema_version": 1,
    "success_criteria": {
      "crisis_2022_sharpe_min": -1.0,
      "locked_holdout_retention_min": 0.5,
      "max_drawdown_max": 0.15
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  },
  {
    "action": "cut_feature_count",
    "directive_id": "remediation_cut_feature_count",
    "evidence": {
      "dsr": 0.066557,
      "leakage_passed": true,
      "locked_holdout_sharpe": 0.692704,
      "n_trials": 86,
      "pbo": 1.0,
      "retention_ratio": 0.460098,
      "selection_sharpe": 1.505556
    },
    "parameter_patch": {
      "active_feature_count_max": 3,
      "freeze_feature_set": [
        "momentum",
        "trend",
        "avwap"
      ],
      "pre_register_parameter_grid": true,
      "w_carry": 0.0,
      "w_reversal": 0.0
    },
    "priority": 3,
    "rationale": "Exact cumulative trial count is high relative to the evidence; shrinking and pre-registering the feature/search space reduces multiple-testing noise before the next holdout run.",
    "schema_version": 1,
    "success_criteria": {
      "dsr_min": 0.95,
      "locked_holdout_retention_min": 0.5,
      "n_trials_increment_max": 5,
      "pbo_max": 0.3
    },
    "target_sessions": [
      "session-1-autoresearch-vector",
      "session-2-qlib-rd-loop"
    ]
  }
]
```
