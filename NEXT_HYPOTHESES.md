# Next Hypotheses

The auditor and autonomous loops append structured, root-cause-oriented hypotheses here. Entries are consumed by future upstream research, Qlib factor-mining, allocation, and execution loops.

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

## Orchestrator priority queue

Priority order for the next autonomous Loopagent iteration:

1. **Reduce execution decay without increasing turnover.** Test passive limit-order placement at or inside the close-derived spread versus the current market-order implementation. Compare fill rate, turnover, ending equity, and Sharpe decay across all three friction cases.
2. **Make the dead-band adaptive.** Replace the fixed 0.06 winner with volatility-scaled or turnover-scaled dead-bands. Require monotonic stress degradation and log every trial to `EXPERIMENTS.jsonl`.
3. **Use non-empty upstream approved strategies when available.** If a real `03_auditor_skfolio/results/approved_strategies.json` artifact appears, validate parameter mapping and compare it against the fallback rather than assuming it is superior.
4. **Strengthen the overfitting audit.** The full auditor now uses CPCV/PBO; keep the lightweight execution-verifier proxy clearly labeled as a proxy and reconcile discrepancies.
5. **Expand risk-negative tests.** Add event-driven tests proving leverage and turnover caps cannot trap an existing position and that the daily-loss kill switch remains triggered after flattening.
6. **Separate signal latency from order latency.** Model one-bar signal staleness explicitly in the strategy adapter in addition to the existing order-insert latency stress case.
7. **Add alert delivery without committed credentials.** If alerting is needed, configure GitHub Actions notifications or another external secret manager; never commit Telegram/chat tokens.

## Auditor feedbackâ€” 2026-12-16T01:03:18Z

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

## Auditor feedback â€” 2026-12-16T01:18:03Z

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

## Auditor feedback â€” 2026-12-16T01:19:41Z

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
