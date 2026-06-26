# Step202 v5 Real API Response Validation Layer

## Status
- Status: `STEP202_V5_REAL_API_RESPONSE_VALIDATION_OK`
- Validation mode: `captured_response_or_manual_fixture_only_no_external_calls`
- Source count: 8
- Pass / warn / fail: 8 / 0 / 0
- Optional missing neutral: 0
- Hard-required failure count: 0
- Live-cutover blocker count: 0

## Price data
- Price data present: True
- Price timeframes: 15m, 1h, 4h, 1d, 3d, 1w, 1M

## Source validation
### price_csv — PASS
- Sample: `/mnt/data/work_step208/crypto_ai_system_step207_v5_expanded_oos_validation/data/price_data/BINANCE_BTCUSDT_P`
- Required for live cutover: True
- Hard-required for system: True
- Neutral on missing/failure: False
- Rows: 7
- Schema valid: True
- Timestamp valid: True
- Numeric fields valid: True

### binance_futures_public — PASS
- Sample: `/mnt/data/work_step208/crypto_ai_system_step207_v5_expanded_oos_validation/data/api_response_samples/binance_futures_public_sample.json`
- Required for live cutover: True
- Hard-required for system: False
- Neutral on missing/failure: True
- Rows: 6
- Schema valid: True
- Timestamp valid: True
- Numeric fields valid: True

### defillama_stablecoins — PASS
- Sample: `/mnt/data/work_step208/crypto_ai_system_step207_v5_expanded_oos_validation/data/api_response_samples/defillama_stablecoins_sample.json`
- Required for live cutover: True
- Hard-required for system: False
- Neutral on missing/failure: True
- Rows: 5
- Schema valid: True
- Timestamp valid: True
- Numeric fields valid: True

### coinmetrics_exchange_flow — PASS
- Sample: `/mnt/data/work_step208/crypto_ai_system_step207_v5_expanded_oos_validation/data/api_response_samples/coinmetrics_exchange_flow_sample.json`
- Required for live cutover: True
- Hard-required for system: False
- Neutral on missing/failure: True
- Rows: 2
- Schema valid: True
- Timestamp valid: True
- Numeric fields valid: True

### farside_btc_etf_flow_manual_csv — PASS
- Sample: `/mnt/data/work_step208/crypto_ai_system_step207_v5_expanded_oos_validation/data/api_response_samples/farside_btc_etf_flow_sample.csv`
- Required for live cutover: True
- Hard-required for system: False
- Neutral on missing/failure: True
- Rows: 2
- Schema valid: True
- Timestamp valid: True
- Numeric fields valid: True

### hyperliquid_public — PASS
- Sample: `/mnt/data/work_step208/crypto_ai_system_step207_v5_expanded_oos_validation/data/api_response_samples/hyperliquid_public_sample.json`
- Required for live cutover: False
- Hard-required for system: False
- Neutral on missing/failure: True
- Rows: 3
- Schema valid: True
- Timestamp valid: True
- Numeric fields valid: True

### standx_readiness — PASS
- Sample: `/mnt/data/work_step208/crypto_ai_system_step207_v5_expanded_oos_validation/data/api_response_samples/standx_readiness_sample.json`
- Required for live cutover: False
- Hard-required for system: False
- Neutral on missing/failure: True
- Rows: 1
- Schema valid: True
- Timestamp valid: True
- Numeric fields valid: True

### extended_readiness — PASS
- Sample: `/mnt/data/work_step208/crypto_ai_system_step207_v5_expanded_oos_validation/data/api_response_samples/extended_readiness_sample.json`
- Required for live cutover: False
- Hard-required for system: False
- Neutral on missing/failure: True
- Rows: 1
- Schema valid: True
- Timestamp valid: True
- Numeric fields valid: True

## Safety boundary
- live_cutover_allowed: False
- production_cutover_executable: False
- live_mode_enable_allowed: False
- external_api_call_performed: False
- live_order_executed: False
- real_adapter_call_performed: False
- telegram_real_send: False
