"""Adapter registry. Add a new target by writing an adapter and registering it."""

from .base import BaseAdapter, TargetError, RateLimited, UrgentFinding

_REGISTRY = {}


def register(adapter_cls):
    _REGISTRY[adapter_cls.id] = adapter_cls
    return adapter_cls


def available():
    return sorted(_REGISTRY)


def build(target_id, max_requests, min_interval_seconds, adapter_config):
    """Instantiate the adapter named `target_id` with the engagement's bounds."""
    if target_id not in _REGISTRY:
        raise TargetError(
            f"Unknown target '{target_id}'. Available: {', '.join(available())}")
    cls = _REGISTRY[target_id]
    cfg = dict(adapter_config or {})
    cfg["max_requests"] = max_requests
    cfg["min_interval_seconds"] = min_interval_seconds
    return cls(**cfg)


def _register_builtins():
    # Imported lazily so that, e.g., a missing 'requests' only breaks the
    # adapter that needs it, not the whole tool.
    try:
        from .sse_chat import SseChatAdapter
        register(SseChatAdapter)
    except Exception:  # pragma: no cover
        pass
    try:
        from .http_generic import HttpGenericAdapter
        register(HttpGenericAdapter)
    except Exception:  # pragma: no cover
        pass
    try:
        from .openai_compat import OpenAICompatAdapter
        register(OpenAICompatAdapter)
    except Exception:  # pragma: no cover
        pass


_register_builtins()
