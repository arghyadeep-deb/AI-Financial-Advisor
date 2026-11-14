# Allocation evaluation scope, 2026-11-14

Runner: the repository pytest suite, offline, synthetic fixtures only.
`tests/allocation/test_allocation.py::test_independent_cash_cost_stress_goldens`
independently checks adverse 346500 / favourable 501750 paise and fees 5850.
The baseline retains current holdings and puts new money in cash; no sale taxes
or net improvement are claimed with missing cost evidence. Delayed income gives
zero new contribution. Volatility remains unavailable; bounded shocks are not a
calibrated volatility model or forecast.

`tests/test_stage_e.py::test_held_out_rebalance_family` executes four pre-existing
cases from `stage-e-held-out-v1.json`: constraint families include one-paisa
rounding, zero contribution, all-cash targets and existing-equity concentration.
Each is repeated and checked against independently stored target/addition/sale
totals. These cases are now regression evidence, not a fresh blind release set.
No prompt tuning, model judging, market histories or backtest is performed.
There is therefore no look-ahead claim to make: a future backtest is blocked
until point-in-time licensed prices, availability dates and fee evidence exist.

Source/expiry failures, unknown liquidity, infeasibility and policy constraints
are tested by `tests/allocation/`; API source revision fencing, frozen receipts,
cross-owner denial and production gating by `tests/test_stage_e.py` and
`tests/portfolio/`. Actual results and limitations are in
`specs/progress-planning-alloc.md`. Public advice and named products stay closed
independently of these tests. This is backend scenario acceptance only.
