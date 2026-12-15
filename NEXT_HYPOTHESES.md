# Next Hypotheses

The auditor appends structured, root-cause-oriented hypotheses here whenever a strategy is rejected. Entries are consumed by future Session 1 and Session 2 loops.

## Auditor feedback — 2026-12-15T16:45:48Z

- **upstream_session1_signals** (`B_multiple_testing_gate`): in-sample to out-of-sample Sharpe decay. Evidence: `locked-holdout Sharpe retention -19.5% below 50% (selection-window Sharpe 1.24, locked holdout -0.24)`. Next: Shorten signal half-life or add regime-conditional exposure caps; the in-sample edge does not survive walk-forward deployment.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 2.04, 2022 Sharpe -2.17`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.76, 2022 Sharpe -1.75`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

## Auditor feedback — 2026-12-15T16:56:41Z

- **upstream_session1_signals** (`B_multiple_testing_gate`): in-sample to out-of-sample Sharpe decay. Evidence: `locked-holdout Sharpe retention -19.5% below 50% (selection-window Sharpe 1.24, locked holdout -0.24)`. Next: Shorten signal half-life or add regime-conditional exposure caps; the in-sample edge does not survive walk-forward deployment.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.

## Auditor feedback — 2026-12-15T17:04:05Z

- **upstream_session1_signals** (`B_multiple_testing_gate`): in-sample to out-of-sample Sharpe decay. Evidence: `locked-holdout Sharpe retention -19.5% below 50% (selection-window Sharpe 1.24, locked holdout -0.24)`. Next: Shorten signal half-life or add regime-conditional exposure caps; the in-sample edge does not survive walk-forward deployment.
- **inverse_volatility** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
- **distributionally_robust_cvar** (`C_portfolio_tail_risk_loop`): regime concentration in crisis windows. Evidence: `crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78`. Next: Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime.
