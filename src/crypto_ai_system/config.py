from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

import yaml
from dotenv import load_dotenv


@dataclass(frozen=True)
class AppConfig:
    root: Path
    settings: Dict[str, Any]

    def get(self, path: str, default: Any = None) -> Any:
        node: Any = self.settings
        for part in path.split('.'):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node


def _to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {'1', 'true', 'yes', 'y', 'on'}


def load_config(project_root: str | Path | None = None) -> AppConfig:
    root = Path(project_root or Path.cwd()).resolve()
    env_path = root / '.env'
    if env_path.exists():
        load_dotenv(env_path)
    settings_path = root / 'config' / 'settings.yaml'
    if not settings_path.exists():
        raise FileNotFoundError(f'Missing settings file: {settings_path}')
    settings = yaml.safe_load(settings_path.read_text(encoding='utf-8')) or {}

    data = settings.setdefault('data', {})
    data['exchange'] = os.getenv('DEFAULT_EXCHANGE', data.get('exchange', 'extended'))
    data['canonical_symbol'] = os.getenv('DEFAULT_CANONICAL_SYMBOL', data.get('canonical_symbol', 'BTC-PERP'))
    data['exchange_market'] = os.getenv('DEFAULT_EXCHANGE_MARKET', data.get('exchange_market', 'BTC-USD'))
    data['timeframe'] = os.getenv('DEFAULT_TIMEFRAME', data.get('timeframe', 'PT1H'))
    data['limit'] = int(os.getenv('DEFAULT_LIMIT', data.get('limit', 500)))
    data['allow_sample_fallback'] = _to_bool(os.getenv('ALLOW_SAMPLE_FALLBACK', data.get('allow_sample_fallback', True)))

    extended = settings.setdefault('extended', {})
    extended['environment'] = os.getenv('EXTENDED_ENVIRONMENT', extended.get('environment', 'mainnet'))
    if os.getenv('EXTENDED_API_BASE_URL'):
        extended['base_url'] = os.getenv('EXTENDED_API_BASE_URL')
    extended['api_key'] = os.getenv('EXTENDED_API_KEY', extended.get('api_key'))
    extended['user_agent'] = os.getenv('EXTENDED_USER_AGENT', extended.get('user_agent', 'crypto_ai_system_step157e/0.1'))

    coinalyze = settings.setdefault('coinalyze', {})
    coinalyze['api_key'] = os.getenv('COINALYZE_API_KEY', coinalyze.get('api_key'))
    coinalyze['symbol'] = os.getenv('COINALYZE_SYMBOL', coinalyze.get('symbol', 'BTCUSDT_PERP.A'))
    coinalyze['interval'] = os.getenv('COINALYZE_INTERVAL', coinalyze.get('interval', '1hour'))

    additional = settings.setdefault('additional_data', {})
    additional['enabled'] = _to_bool(os.getenv('ADDITIONAL_DATA_ENABLED', additional.get('enabled', True)))
    additional['timeout_seconds'] = float(os.getenv('ADDITIONAL_DATA_TIMEOUT_SECONDS', additional.get('timeout_seconds', 5)))
    additional['network_enabled'] = _to_bool(os.getenv('ADDITIONAL_DATA_NETWORK_ENABLED', additional.get('network_enabled', False)))

    binance_futures = additional.setdefault('binance_futures', {})
    binance_futures['enabled'] = _to_bool(os.getenv('BINANCE_FUTURES_PUBLIC_ENABLED', binance_futures.get('enabled', True)))
    binance_futures['base_url'] = os.getenv('BINANCE_FUTURES_PUBLIC_BASE_URL', binance_futures.get('base_url', 'https://fapi.binance.com'))
    binance_futures['symbol'] = os.getenv('BINANCE_FUTURES_SYMBOL', binance_futures.get('symbol', 'BTCUSDT'))
    binance_futures['pair'] = os.getenv('BINANCE_FUTURES_PAIR', binance_futures.get('pair', binance_futures.get('symbol', 'BTCUSDT')))
    binance_futures['period'] = os.getenv('BINANCE_FUTURES_PERIOD', binance_futures.get('period', '1h'))
    binance_futures['limit'] = int(os.getenv('BINANCE_FUTURES_LIMIT', binance_futures.get('limit', 100)))

    coinmetrics_extra = additional.setdefault('coinmetrics', {})
    coinmetrics_extra['enabled'] = _to_bool(os.getenv('COINMETRICS_ENABLED', coinmetrics_extra.get('enabled', True)))
    coinmetrics_extra['base_url'] = os.getenv('COINMETRICS_BASE_URL', coinmetrics_extra.get('base_url', 'https://community-api.coinmetrics.io/v4'))
    coinmetrics_extra['asset'] = os.getenv('COINMETRICS_ASSET', coinmetrics_extra.get('asset', 'btc'))
    coinmetrics_extra['frequency'] = os.getenv('COINMETRICS_FREQUENCY', coinmetrics_extra.get('frequency', '1d'))
    coinmetrics_extra['page_size'] = int(os.getenv('COINMETRICS_PAGE_SIZE', coinmetrics_extra.get('page_size', 200)))

    farside = additional.setdefault('farside', {})
    farside['enabled'] = _to_bool(os.getenv('FARSIDE_ETF_FLOW_ENABLED', farside.get('enabled', True)))
    farside['csv_path'] = os.getenv('FARSIDE_BTC_ETF_FLOW_CSV', farside.get('csv_path', 'data/raw/etf/farside_btc_etf_flow.csv'))

    defillama = additional.setdefault('defillama', {})
    defillama['enabled'] = _to_bool(os.getenv('DEFILLAMA_STABLECOINS_ENABLED', defillama.get('enabled', True)))
    defillama['base_url'] = os.getenv('DEFILLAMA_STABLECOINS_BASE_URL', defillama.get('base_url', 'https://stablecoins.llama.fi'))

    feature_store = settings.setdefault('feature_store', {})
    feature_store['extra_data_asof_tolerance'] = os.getenv('FEATURE_STORE_EXTRA_DATA_ASOF_TOLERANCE', feature_store.get('extra_data_asof_tolerance', '3D'))
    feature_store['research_matrix_mode'] = os.getenv('RESEARCH_FEATURE_MATRIX_MODE', feature_store.get('research_matrix_mode', 'live'))

    trading_cfg = settings.setdefault('trading', {})
    trading_cfg['use_research_signal_gate'] = _to_bool(os.getenv('USE_RESEARCH_SIGNAL_GATE', trading_cfg.get('use_research_signal_gate', True)))
    trading_cfg['risk_level_reduced_position_multiplier'] = float(os.getenv('RISK_LEVEL_REDUCED_POSITION_MULTIPLIER', trading_cfg.get('risk_level_reduced_position_multiplier', 0.5)))
    trading_cfg['risk_level_blocked_position_multiplier'] = float(os.getenv('RISK_LEVEL_BLOCKED_POSITION_MULTIPLIER', trading_cfg.get('risk_level_blocked_position_multiplier', 0.0)))

    backtest = settings.setdefault('backtest', {})
    backtest['maker_fee_bps'] = float(os.getenv('MAKER_FEE_BPS', backtest.get('maker_fee_bps', 0)))
    backtest['taker_fee_bps'] = float(os.getenv('TAKER_FEE_BPS', backtest.get('taker_fee_bps', 2.5)))
    backtest['slippage_bps'] = float(os.getenv('SLIPPAGE_BPS', backtest.get('slippage_bps', 3)))

    safety = settings.setdefault('safety', {})
    safety['live_trading_enabled'] = _to_bool(os.getenv('LIVE_TRADING_ENABLED', safety.get('live_trading_enabled', False)))
    safety['testnet_signed_order_enabled'] = _to_bool(os.getenv('TESTNET_SIGNED_ORDER_ENABLED', safety.get('testnet_signed_order_enabled', False)))

    venue = settings.setdefault('venue', {})
    venues_raw = os.getenv('SUPPORTED_EXECUTION_VENUES')
    if venues_raw:
        venue['supported_execution_venues'] = [x.strip().lower() for x in venues_raw.split(',') if x.strip()]
    venue['schema_enabled'] = _to_bool(os.getenv('VENUE_SCHEMA_ENABLED', venue.get('schema_enabled', True)))
    venue['default_execution_venue'] = os.getenv('DEFAULT_EXECUTION_VENUE', venue.get('default_execution_venue', 'extended'))

    venue_policy = venue.setdefault('source_policy', {})
    venue_policy['price_csv_live_order_source_allowed'] = _to_bool(os.getenv('PRICE_CSV_LIVE_ORDER_SOURCE_ALLOWED', venue_policy.get('price_csv_live_order_source_allowed', False)))
    venue_policy['sample_live_order_source_allowed'] = _to_bool(os.getenv('SAMPLE_LIVE_ORDER_SOURCE_ALLOWED', venue_policy.get('sample_live_order_source_allowed', False)))
    venue_policy['fallback_live_order_source_allowed'] = _to_bool(os.getenv('FALLBACK_LIVE_ORDER_SOURCE_ALLOWED', venue_policy.get('fallback_live_order_source_allowed', False)))
    venue_policy['optional_research_collectors_live_order_source_allowed'] = _to_bool(os.getenv('OPTIONAL_RESEARCH_COLLECTORS_LIVE_ORDER_SOURCE_ALLOWED', venue_policy.get('optional_research_collectors_live_order_source_allowed', False)))

    venue_health = venue.setdefault('health', {})
    venue_health['max_source_freshness_sec'] = float(os.getenv('VENUE_HEALTH_MAX_SOURCE_FRESHNESS_SEC', venue_health.get('max_source_freshness_sec', 180)))
    venue_health['max_orderbook_age_sec'] = float(os.getenv('VENUE_HEALTH_MAX_ORDERBOOK_AGE_SEC', venue_health.get('max_orderbook_age_sec', 30)))
    venue_health['max_websocket_lag_sec'] = float(os.getenv('VENUE_HEALTH_MAX_WEBSOCKET_LAG_SEC', venue_health.get('max_websocket_lag_sec', 10)))
    venue_health['max_last_trade_age_sec'] = float(os.getenv('VENUE_HEALTH_MAX_LAST_TRADE_AGE_SEC', venue_health.get('max_last_trade_age_sec', 30)))
    venue_health['max_spread_bps'] = float(os.getenv('VENUE_HEALTH_MAX_SPREAD_BPS', venue_health.get('max_spread_bps', 5)))
    venue_health['min_depth_notional'] = float(os.getenv('VENUE_HEALTH_MIN_DEPTH_NOTIONAL', venue_health.get('min_depth_notional', 10000)))

    production_gate = settings.setdefault('production_entry_gate', {})
    production_gate['enabled'] = _to_bool(os.getenv('PRODUCTION_ENTRY_GATE_ENABLED', production_gate.get('enabled', True)))
    production_gate['max_price_divergence_bps'] = float(os.getenv('PRODUCTION_ENTRY_GATE_MAX_PRICE_DIVERGENCE_BPS', production_gate.get('max_price_divergence_bps', 15)))
    production_gate['max_daily_loss_pct'] = float(os.getenv('PRODUCTION_ENTRY_GATE_MAX_DAILY_LOSS_PCT', production_gate.get('max_daily_loss_pct', 3.0)))
    production_gate['max_open_positions'] = int(os.getenv('PRODUCTION_ENTRY_GATE_MAX_OPEN_POSITIONS', production_gate.get('max_open_positions', 1)))
    production_gate['max_consecutive_losses'] = int(os.getenv('PRODUCTION_ENTRY_GATE_MAX_CONSECUTIVE_LOSSES', production_gate.get('max_consecutive_losses', 3)))
    production_gate['max_leverage'] = float(os.getenv('PRODUCTION_ENTRY_GATE_MAX_LEVERAGE', production_gate.get('max_leverage', 3.0)))

    standx = venue.setdefault('standx', {})
    standx['dusd_max_peg_deviation_pct'] = float(os.getenv('STANDX_DUSD_MAX_PEG_DEVIATION_PCT', standx.get('dusd_max_peg_deviation_pct', 0.50)))
    standx['dusd_min_available_balance'] = float(os.getenv('STANDX_DUSD_MIN_AVAILABLE_BALANCE', standx.get('dusd_min_available_balance', 0)))


    # Step172 v5 Hot/Cold Path settings
    event_bus = settings.setdefault('event_bus', {})
    event_bus['backend'] = os.getenv('EVENT_BUS_BACKEND', event_bus.get('backend', 'local_jsonl'))
    event_bus['local_jsonl_path'] = os.getenv('EVENT_BUS_LOCAL_JSONL_PATH', event_bus.get('local_jsonl_path', 'data/events/hot_path_events.jsonl'))
    event_bus['dead_letter_path'] = os.getenv('EVENT_BUS_DEAD_LETTER_PATH', event_bus.get('dead_letter_path', 'data/events/dead_letter.jsonl'))
    event_bus['redis_stream_name'] = os.getenv('EVENT_BUS_REDIS_STREAM_NAME', event_bus.get('redis_stream_name', 'crypto_ai_events'))
    event_bus['publish_timeout_ms'] = float(os.getenv('EVENT_BUS_PUBLISH_TIMEOUT_MS', event_bus.get('publish_timeout_ms', 20)))

    hot_path = settings.setdefault('hot_path', {})
    hot_path['enabled'] = _to_bool(os.getenv('HOT_PATH_ENABLED', hot_path.get('enabled', True)))
    hot_path['allow_live_execution'] = _to_bool(os.getenv('HOT_PATH_ALLOW_LIVE_EXECUTION', hot_path.get('allow_live_execution', False)))
    hot_path['total_hot_path_budget_ms'] = float(os.getenv('HOT_PATH_TOTAL_BUDGET_MS', hot_path.get('total_hot_path_budget_ms', 300)))
    hot_path['publish_events'] = _to_bool(os.getenv('HOT_PATH_PUBLISH_EVENTS', hot_path.get('publish_events', True)))

    cold_path = settings.setdefault('cold_path', {})
    cold_path['enabled'] = _to_bool(os.getenv('COLD_PATH_ENABLED', cold_path.get('enabled', True)))
    cold_path['store_dir'] = os.getenv('COLD_PATH_STORE_DIR', cold_path.get('store_dir', 'data/stores'))
    cold_path['worker_batch_size'] = int(os.getenv('COLD_PATH_WORKER_BATCH_SIZE', cold_path.get('worker_batch_size', 500)))

    # Step175 v5 StandX AuthDaemon settings
    standx_auth = settings.setdefault('standx_auth', {})
    standx_auth['enabled'] = _to_bool(os.getenv('STANDX_AUTH_ENABLED', standx_auth.get('enabled', False)))
    standx_auth['refresh_before_expiry_ratio'] = float(os.getenv('STANDX_AUTH_REFRESH_BEFORE_EXPIRY_RATIO', standx_auth.get('refresh_before_expiry_ratio', 0.75)))
    standx_auth['min_token_ttl_sec_for_order'] = float(os.getenv('STANDX_AUTH_MIN_TOKEN_TTL_SEC_FOR_ORDER', standx_auth.get('min_token_ttl_sec_for_order', 60)))
    standx_auth['adapter_refresh_allowed'] = _to_bool(os.getenv('STANDX_AUTH_ADAPTER_REFRESH_ALLOWED', standx_auth.get('adapter_refresh_allowed', False)))
    standx_auth['token_missing_behavior'] = os.getenv('STANDX_AUTH_TOKEN_MISSING_BEHAVIOR', standx_auth.get('token_missing_behavior', 'block_order'))
    standx_auth['refresh_failure_behavior'] = os.getenv('STANDX_AUTH_REFRESH_FAILURE_BEHAVIOR', standx_auth.get('refresh_failure_behavior', 'mark_venue_degraded'))
    standx_auth['token_cache_source'] = os.getenv('STANDX_AUTH_TOKEN_CACHE_SOURCE', standx_auth.get('token_cache_source', 'memory'))


    # Step185 v5 Venue Control Gate settings
    venue_control = settings.setdefault('venue_control', {})
    venue_control['enabled'] = _to_bool(os.getenv('VENUE_CONTROL_ENABLED', venue_control.get('enabled', True)))
    venue_control['status_path'] = os.getenv('VENUE_CONTROL_STATUS_PATH', venue_control.get('status_path', 'storage/latest/venue_control_status.json'))
    venue_control['fail_closed_on_corrupt_file'] = _to_bool(os.getenv('VENUE_CONTROL_FAIL_CLOSED_ON_CORRUPT_FILE', venue_control.get('fail_closed_on_corrupt_file', True)))

    return AppConfig(root=root, settings=settings)
