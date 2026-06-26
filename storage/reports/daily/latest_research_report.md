# Crypto AI System Market Report

Timestamp: 2026-06-24 03:00:00+00:00
Symbol: BTC-PERP
Exchange Market: BTCUSDT.P
Data Source: price_data_binance_tradingview
Data Source Role: RESEARCH_BACKTEST_ONLY
Regime: UNCLEAR
Condition: NEUTRAL_WAIT
Score: -0.031
Bias: NEUTRAL
MTF Bias: BEARISH
MTF Alignment Score: -0.875

## Research Signal
Signal ID: 29fb7273004af31c
Data Source Role: RESEARCH_BACKTEST_ONLY
Trading Allowed By Data Source: False
Entry Side: FLAT
Entry Allowed: False
Entry Confidence: 0.031
Block Reasons:
- NON_LIVE_EXECUTION_DATA_SOURCE:price_data_binance_tradingview
- NO_SCORE_CONDITION_ALIGNMENT

## Additional Data Context
| Component | Latest Feature | Score / Signal |
|---|---:|---:|
| Binance Futures | taker ratio n/a, top position LS n/a | 0.000 |
| Exchange Flow | netflow BTC n/a, z30 n/a | 0.000 |
| ETF Flow | 1d USDm n/a, 5d USDm n/a | 0.000 |
| Stablecoin Liquidity | 7d change n/a, 30d change n/a | 0.000 |

## Multi-Timeframe Price Context
MTF Bias: BEARISH
MTF Alignment Score: -0.875

| TF | Trend | Close | 1-Bar Change | RSI | Rows | Latest |
|---|---:|---:|---:|---:|---:|---|
| 15m | BEARISH_MIXED | 62573.90 | 0.03% | 44.11 | 500 | 2026-06-24 03:15:00+00:00 |
| 1h | BEARISH | 62566.70 | -0.05% | 42.16 | 500 | 2026-06-24 03:00:00+00:00 |
| 4h | BEARISH | 62552.50 | -0.23% | 38.17 | 500 | 2026-06-24 00:00:00+00:00 |
| 1d | BEARISH | 62556.50 | -0.22% | 36.95 | 500 | 2026-06-24 00:00:00+00:00 |
| 3d | BEARISH | 62565.70 | -0.21% | 34.77 | 500 | 2026-06-24 00:00:00+00:00 |
| 1w | BEARISH | 62565.70 | -1.14% | 34.97 | 356 | 2026-06-22 00:00:00+00:00 |
| 1m | BEARISH_MIXED | 62580.30 | -15.03% | 42.31 | 82 | 2026-06-01 00:00:00+00:00 |

## Base Case
Neutral: no clear asymmetric setup. Preserve capital and wait for cleaner regime confirmation.

## Bullish Case
Bullish case: price holds above MA20 (62490.54) and MA50 (63513.04), OI expansion remains controlled (0.00%), funding does not become excessively crowded (0.00000), and flow/liquidity confirmation improves (exchange 0.00, ETF 0.00, stablecoin 0.00).

## Bearish Case
Bearish case: price loses MA20/MA50 support, mark/index basis weakens, exchange netflow turns into sell pressure, ETF flow deteriorates, and liquidation or OI expansion confirms downside continuation.

## Invalidation
Invalidation: close crosses against the active setup by more than ATR buffer (316.54) or regime flips from UNCLEAR to UNCLEAR/RANGE.

## Watchlist
- Current close: 62566.70
- MA20/MA50 alignment
- ADX/regime label
- funding z-score
- OI change
- Binance taker buy/sell ratio
- exchange netflow z-score
- ETF 5d flow
- stablecoin 7d supply change
- spread bps
- liquidation imbalance
