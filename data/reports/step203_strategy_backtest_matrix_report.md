# Step203 v5 Strategy Backtest Matrix Execution

## Status
- Status: `STEP203_V5_STRATEGY_BACKTEST_MATRIX_EXECUTION_OK`
- Experiments executed: 48/48
- Comparison groups: 24/24
- Backtest execution performed: True
- Live order executed: False

## Matrix
- Timeframes: 15m, 1h, 4h
- RR values: 2.0, 2.5, 3.0, 4.0
- Sides: LONG, SHORT
- Permission modes: price_structure_only, research_signal_v2_permission_gate

## Top candidates
- `15m_RR4_SHORT` preferred `research_signal_v2_permission_gate` | exp_delta=0.3334, retention=0.61
- `15m_RR3_SHORT` preferred `research_signal_v2_permission_gate` | exp_delta=0.2124, retention=0.61
- `1h_RR2.5_SHORT` preferred `research_signal_v2_permission_gate` | exp_delta=0.1738, retention=0.64
- `1h_RR3_SHORT` preferred `research_signal_v2_permission_gate` | exp_delta=0.1734, retention=0.64
- `15m_RR2.5_SHORT` preferred `research_signal_v2_permission_gate` | exp_delta=0.1612, retention=0.61
- `1h_RR2_SHORT` preferred `research_signal_v2_permission_gate` | exp_delta=0.1425, retention=0.64
- `15m_RR2_LONG` preferred `research_signal_v2_permission_gate` | exp_delta=0.1204, retention=0.56
- `1h_RR4_SHORT` preferred `research_signal_v2_permission_gate` | exp_delta=0.1176, retention=0.64
- `15m_RR2_SHORT` preferred `research_signal_v2_permission_gate` | exp_delta=0.1165, retention=0.61
- `15m_RR2.5_LONG` preferred `research_signal_v2_permission_gate` | exp_delta=0.0581, retention=0.56

## Risk notes
- This is an execution of the Step201 matrix on available local BTC price CSV data only.
- ResearchSignal v2 permission gate is represented by a deterministic proxy filter until calibrated feature-store labels are available.
- Results are not production trading approval and must be followed by walk-forward and paper trading validation.
- Low-sample rows must not be promoted even if win rate is high.

## First 8 comparison results
- `15m_RR2.5_LONG` LONG RR 2.5: price_exp=0.1820, gate_exp=0.2402, preferred=research_signal_v2_permission_gate
- `15m_RR2.5_SHORT` SHORT RR 2.5: price_exp=0.0414, gate_exp=0.2026, preferred=research_signal_v2_permission_gate
- `15m_RR2_LONG` LONG RR 2.0: price_exp=0.1316, gate_exp=0.2520, preferred=research_signal_v2_permission_gate
- `15m_RR2_SHORT` SHORT RR 2.0: price_exp=0.0086, gate_exp=0.1251, preferred=research_signal_v2_permission_gate
- `15m_RR3_LONG` LONG RR 3.0: price_exp=0.1754, gate_exp=0.1654, preferred=research_signal_v2_permission_gate
- `15m_RR3_SHORT` SHORT RR 3.0: price_exp=0.0367, gate_exp=0.2491, preferred=research_signal_v2_permission_gate
- `15m_RR4_LONG` LONG RR 4.0: price_exp=0.0734, gate_exp=-0.0063, preferred=price_structure_only
- `15m_RR4_SHORT` SHORT RR 4.0: price_exp=0.0321, gate_exp=0.3654, preferred=research_signal_v2_permission_gate

