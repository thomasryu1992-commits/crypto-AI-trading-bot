from __future__ import annotations

from typing import Any, Dict

import pandas as pd

from crypto_ai_system.config import AppConfig
from crypto_ai_system.data.collectors import collect_extended_market_bundle
from crypto_ai_system.data.additional_data_collector import collect_additional_data_package
from crypto_ai_system.data.data_source_policy import classify_data_source
from crypto_ai_system.research.research_bot import ResearchBot
from crypto_ai_system.storage.csv_backup import append_df_csv
from crypto_ai_system.storage.latest import write_latest
from crypto_ai_system.storage.paths import ensure_storage_dirs
from crypto_ai_system.storage.raw_store import store_raw_bundle
from crypto_ai_system.storage.normalized_store import store_normalized_frames
from crypto_ai_system.storage.jsonl import append_jsonl
from crypto_ai_system.features.research_feature_matrix import persist_feature_store_outputs


def run_raw_to_score_pipeline(cfg: AppConfig) -> Dict[str, Any]:
    paths = ensure_storage_dirs(cfg)
    ohlcv, derivatives, mark, index, orderbook, source = collect_extended_market_bundle(cfg)
    source_policy = classify_data_source(source)
    additional_package = collect_additional_data_package(cfg, persist=False)

    # Persist both raw and normalized views before analysis for reproducibility.
    raw_payload = {
        'ohlcv_raw': ohlcv,
        'derivatives_raw': derivatives,
        'mark_price_raw': mark,
        'index_price_raw': index,
    }
    raw_payload.update(additional_package.raw_frames)
    raw_files = store_raw_bundle(cfg, raw_payload)
    normalized_payload = {
        'candles': ohlcv,
        'derivatives': derivatives,
        'mark_price': mark,
        'index_price': index,
    }
    normalized_payload.update(additional_package.feature_frames)
    normalized_files = store_normalized_frames(cfg, normalized_payload)

    bot = ResearchBot(cfg)
    orderbook = dict(orderbook or {})
    orderbook['additional_data'] = additional_package.to_summary()
    orderbook['additional_feature_snapshot'] = additional_package.feature_snapshot
    orderbook['additional_feature_frames'] = additional_package.feature_frames
    result = bot.analyze(ohlcv, derivatives, mark=mark, index=index, orderbook=orderbook, source=source)
    research_feature_matrix = getattr(bot, 'latest_feature_matrix', pd.DataFrame())
    research_feature_matrix_live = getattr(bot, 'latest_feature_matrix_live', research_feature_matrix)
    research_feature_matrix_backtest = getattr(bot, 'latest_feature_matrix_backtest', pd.DataFrame())
    feature_store_files = persist_feature_store_outputs(
        cfg,
        feature_frames=additional_package.feature_frames,
        research_feature_matrix=research_feature_matrix,
        research_feature_matrix_live=research_feature_matrix_live,
        research_feature_matrix_backtest=research_feature_matrix_backtest,
    )
    payload = result.to_dict()
    payload['source'] = source
    payload['source_policy'] = source_policy.to_dict()
    payload['raw_files'] = raw_files
    payload['normalized_files'] = normalized_files
    payload['feature_store_files'] = feature_store_files
    payload['research_feature_matrix'] = {
        'rows': int(len(research_feature_matrix)) if isinstance(research_feature_matrix, pd.DataFrame) else 0,
        'columns': list(research_feature_matrix.columns) if isinstance(research_feature_matrix, pd.DataFrame) else [],
        'mode': 'live',
        'backtest_rows': int(len(research_feature_matrix_backtest)) if isinstance(research_feature_matrix_backtest, pd.DataFrame) else 0,
        'backtest_columns': list(research_feature_matrix_backtest.columns) if isinstance(research_feature_matrix_backtest, pd.DataFrame) else [],
    }
    payload['additional_data'] = additional_package.to_summary()
    payload.setdefault('snapshot', {})['source'] = source
    payload['snapshot']['data_source'] = source
    payload['snapshot']['data_source_role'] = source_policy.role
    payload['snapshot']['trading_allowed_by_data_source'] = source_policy.trading_allowed
    payload['snapshot']['data_block_reasons'] = source_policy.block_reasons or payload['snapshot'].get('data_block_reasons', [])

    signal = payload.get('research_signal') or {}
    signal['data_source'] = source
    signal['data_source_role'] = source_policy.role
    signal['trading_allowed_by_data_source'] = source_policy.trading_allowed
    if source_policy.block_reasons:
        signal['block_reasons'] = sorted(set((signal.get('block_reasons') or []) + source_policy.block_reasons))
        signal['entry_allowed'] = False
    payload['research_signal'] = signal

    write_latest(paths['latest'] / 'additional_data_snapshot.json', additional_package.to_summary())
    write_latest(paths['latest'] / 'additional_feature_snapshot.json', additional_package.feature_snapshot)
    write_latest(paths['latest'] / 'research_snapshot.json', payload['snapshot'])
    write_latest(paths['latest'] / 'research_signal.json', signal)
    write_latest(paths['latest'] / 'market_condition_snapshot.json', payload['condition'])
    report_path = cfg.root / 'storage' / 'reports' / 'daily' / 'latest_research_report.md'
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(payload['report_markdown'], encoding='utf-8')
    append_df_csv(paths['spreadsheet_backup'] / 'research_scored_history.csv', pd.DataFrame([payload['snapshot']]), dedup_subset=['timestamp'])
    append_df_csv(paths['spreadsheet_backup'] / 'research_signal_history.csv', pd.DataFrame([signal]), dedup_subset=['signal_id'])
    append_jsonl(paths['signals'] / 'research_signal.jsonl', signal)
    return payload
