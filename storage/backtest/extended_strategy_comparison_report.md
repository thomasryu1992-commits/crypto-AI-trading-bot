# Extended Strategy Comparison Report — Step157E

This report compares Extended-specific backtest candidates using USDC settlement, Extended fee/slippage assumptions, funding payment approximation, spread guard, and OI/funding filters.

## Top Candidates

|   candidate_id |   exit_policy.tp1_r |   exit_policy.tp1_size_pct |   exit_policy.atr_multiplier |   exit_policy.trailing_atr_multiplier |   exit_policy.time_stop_candles | entry_policy.funding_filter_mode   | entry_policy.oi_filter_mode   |   entry_policy.spread_bps_block |   total_trades |   win_rate |   profit_factor |   total_return_pct |   max_drawdown_pct |   expectancy_r |   average_r |   tp1_hit_rate |   breakeven_stop_rate |    score |
|---------------:|--------------------:|---------------------------:|-----------------------------:|--------------------------------------:|--------------------------------:|:-----------------------------------|:------------------------------|--------------------------------:|---------------:|-----------:|----------------:|-------------------:|-------------------:|---------------:|------------:|---------------:|----------------------:|---------:|
|            145 |                   1 |                        0.3 |                            2 |                                   1.5 |                              12 | off                                | off                           |                               5 |             17 |   0.529412 |        0.812937 |           -1.33634 |           -3.16871 |     -0.0756674 |  -0.0756674 |       0.529412 |              0.529412 | 0.255218 |
|            146 |                   1 |                        0.3 |                            2 |                                   1.5 |                              12 | off                                | off                           |                              10 |             17 |   0.529412 |        0.812937 |           -1.33634 |           -3.16871 |     -0.0756674 |  -0.0756674 |       0.529412 |              0.529412 | 0.255218 |
|            147 |                   1 |                        0.3 |                            2 |                                   1.5 |                              12 | off                                | normal                        |                               5 |             17 |   0.529412 |        0.812937 |           -1.33634 |           -3.16871 |     -0.0756674 |  -0.0756674 |       0.529412 |              0.529412 | 0.255218 |
|            148 |                   1 |                        0.3 |                            2 |                                   1.5 |                              12 | off                                | normal                        |                              10 |             17 |   0.529412 |        0.812937 |           -1.33634 |           -3.16871 |     -0.0756674 |  -0.0756674 |       0.529412 |              0.529412 | 0.255218 |
|            149 |                   1 |                        0.3 |                            2 |                                   1.5 |                              12 | normal                             | off                           |                               5 |             17 |   0.529412 |        0.812937 |           -1.33634 |           -3.16871 |     -0.0756674 |  -0.0756674 |       0.529412 |              0.529412 | 0.255218 |
|            150 |                   1 |                        0.3 |                            2 |                                   1.5 |                              12 | normal                             | off                           |                              10 |             17 |   0.529412 |        0.812937 |           -1.33634 |           -3.16871 |     -0.0756674 |  -0.0756674 |       0.529412 |              0.529412 | 0.255218 |
|            151 |                   1 |                        0.3 |                            2 |                                   1.5 |                              12 | normal                             | normal                        |                               5 |             17 |   0.529412 |        0.812937 |           -1.33634 |           -3.16871 |     -0.0756674 |  -0.0756674 |       0.529412 |              0.529412 | 0.255218 |
|            152 |                   1 |                        0.3 |                            2 |                                   1.5 |                              12 | normal                             | normal                        |                              10 |             17 |   0.529412 |        0.812937 |           -1.33634 |           -3.16871 |     -0.0756674 |  -0.0756674 |       0.529412 |              0.529412 | 0.255218 |
|            153 |                   1 |                        0.3 |                            2 |                                   1.5 |                              24 | off                                | off                           |                               5 |             17 |   0.529412 |        0.674071 |           -2.79036 |           -3.7497  |     -0.162389  |  -0.162389  |       0.529412 |              0.529412 | 0.179716 |
|            154 |                   1 |                        0.3 |                            2 |                                   1.5 |                              24 | off                                | off                           |                              10 |             17 |   0.529412 |        0.674071 |           -2.79036 |           -3.7497  |     -0.162389  |  -0.162389  |       0.529412 |              0.529412 | 0.179716 |

## Best Candidate Summary

- candidate_id: 145
- exit_policy.tp1_r: 1.0
- exit_policy.tp1_size_pct: 0.3
- exit_policy.atr_multiplier: 2.0
- exit_policy.trailing_atr_multiplier: 1.5
- exit_policy.time_stop_candles: 12
- entry_policy.funding_filter_mode: off
- entry_policy.oi_filter_mode: off
- entry_policy.spread_bps_block: 5
- total_trades: 17
- win_rate: 0.5294117647058824
- profit_factor: 0.8129370902326104
- total_return_pct: -1.3363366484270611
- max_drawdown_pct: -3.1687068902057622
- expectancy_r: -0.07566735521914708
- average_r: -0.07566735521914715
- tp1_hit_rate: 0.5294117647058824
- breakeven_stop_rate: 0.5294117647058824
- score: 0.25521846096889267