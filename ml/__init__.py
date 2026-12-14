"""Public API of /ml:
   predict(values) -> {"p", "drivers"}     metrics() -> 4 fractions     train()     level(p)
Normal mode: falls back to the stub if the real model cannot load.
API_STRICT=1: a broken import or missing model files RAISES, so a bad deploy stops."""
import os

_STRICT = os.environ.get("API_STRICT") == "1"
try:
    from .model import predict, metrics, get_metrics, train, level, check_ready
    if _STRICT:
        check_ready()
except Exception:
    if _STRICT:
        raise
    from .stub import predict, metrics, get_metrics, train, level  # pragma: no cover
