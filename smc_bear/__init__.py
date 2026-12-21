"""Estrategia SMC bajista H4 (dirección) / M15 (entrada). Solo backtest y paper trading."""
from .config import ConfigError, load_config, validate
from .engine import SignalEngine, SignalState

__all__ = ["ConfigError", "load_config", "validate", "SignalEngine", "SignalState"]
