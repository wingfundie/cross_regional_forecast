"""Isolated precipitation and temperature revision research."""

from importlib import import_module

__all__ = ["config", "ingest", "events", "flex_model", "fragility_model", "nem_bridge", "report",
           "refresh", "bundle", "forward", "performance_report"]


def __getattr__(name):
    """Keep model libraries and acquisition clients out of cached report builds."""
    if name in __all__:
        return import_module(f".{name}", __name__)
    raise AttributeError(name)
