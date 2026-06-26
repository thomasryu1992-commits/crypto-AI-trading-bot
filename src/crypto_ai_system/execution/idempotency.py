from __future__ import annotations

import hashlib
import json
from typing import Any, Dict


def make_idempotency_key(payload: Dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()[:24]
