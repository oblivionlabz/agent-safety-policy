"""Agent Safety Policy — YAML-based allow/ask/block rules engine for coding agents."""

from .policy import Policy, Verdict

__all__ = ["Policy", "Verdict"]
__version__ = "0.1.0"
