"""Core policy engine — loads YAML policy files and evaluates actions."""

from __future__ import annotations

import fnmatch
import os
import sys
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore[assignment]


class Verdict(Enum):
    """The result of checking an action against a policy."""

    ALLOWED = "allowed"
    NEEDS_APPROVAL = "needs_approval"
    BLOCKED = "blocked"

    def __str__(self) -> str:
        return self.value


@dataclass
class Policy:
    """A loaded agent safety policy.

    Attributes:
        allow: Actions the agent may perform autonomously.
        ask:   Actions that require explicit human approval.
        block: Actions that are forbidden regardless of context.
    """

    allow: List[str]
    ask: List[str]
    block: List[str]

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    @classmethod
    def load(cls, path: str) -> "Policy":
        """Load a policy from a YAML file.

        Expected structure::

            policy:
              version: 1
              allow: [read:*, test:*]
              ask:   [install:*, git:push]
              block: [deploy:production, ci:config]
        """
        if yaml is None:
            raise RuntimeError(
                "PyYAML is required. Install with: pip install agent-safety-policy"
            )

        with open(path, "r") as fh:
            raw = yaml.safe_load(fh)

        if not isinstance(raw, dict) or "policy" not in raw:
            raise ValueError(
                f"Invalid policy file {path!r}: missing top-level 'policy' key"
            )

        p = raw["policy"]
        if not isinstance(p, dict):
            raise ValueError(f"Invalid policy file {path!r}: 'policy' must be a mapping")

        return cls(
            allow=_to_list(p.get("allow", [])),
            ask=_to_list(p.get("ask", [])),
            block=_to_list(p.get("block", [])),
        )

    # ------------------------------------------------------------------
    # Evaluation
    # ------------------------------------------------------------------

    def check(self, action: str) -> Verdict:
        """Evaluate *action* against this policy.

        Resolution order (first match wins):
          1. If the action matches a ``block`` pattern → ``BLOCKED``.
          2. If the action matches an ``ask`` pattern   → ``NEEDS_APPROVAL``.
          3. If the action matches an ``allow`` pattern  → ``ALLOWED``.
          4. Otherwise                                  → ``NEEDS_APPROVAL`` (safe default).
        """
        if _matches_any(action, self.block):
            return Verdict.BLOCKED
        if _matches_any(action, self.ask):
            return Verdict.NEEDS_APPROVAL
        if _matches_any(action, self.allow):
            return Verdict.ALLOWED
        # Unlisted actions require approval by default.
        return Verdict.NEEDS_APPROVAL

    def check_batch(self, actions: List[str]) -> List[Verdict]:
        """Evaluate multiple actions in one call."""
        return [self.check(a) for a in actions]


# ------------------------------------------------------------------
# Internal helpers
# ------------------------------------------------------------------


def _to_list(val):
    if isinstance(val, list):
        return val
    if isinstance(val, str):
        return [val]
    return []


def _matches_any(action: str, patterns: List[str]) -> bool:
    """Return True if *action* matches any glob *pattern* in the list."""
    for pattern in patterns:
        if fnmatch.fnmatch(action, pattern):
            return True
    return False


# ------------------------------------------------------------------
# CLI entry point
# ------------------------------------------------------------------


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point (``agent-safety-policy``)."""
    if argv is None:
        argv = sys.argv[1:]

    import argparse

    parser = argparse.ArgumentParser(
        prog="agent-safety-policy",
        description="YAML-based allow/ask/block rules engine for coding agents.",
    )
    parser.add_argument(
        "-p", "--policy",
        default=os.environ.get("AGENT_SAFETY_POLICY", "policy.yaml"),
        help="Path to the policy YAML file (default: policy.yaml, or $AGENT_SAFETY_POLICY)",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    # --- check ---
    check_parser = sub.add_parser("check", help="Check whether an action is allowed")
    check_parser.add_argument("action", help="The action to check (e.g. 'git:push')")

    # --- batch ---
    batch_parser = sub.add_parser("batch", help="Check multiple actions from a file")
    batch_parser.add_argument("file", help="Path to a file with one action per line")

    # --- list ---
    list_parser = sub.add_parser("list", help="List all rules in the policy")
    list_parser.add_argument(
        "--section",
        choices=["allow", "ask", "block"],
        help="Only show rules from this section",
    )

    args = parser.parse_args(argv)

    # Load policy
    try:
        policy = Policy.load(args.policy)
    except FileNotFoundError:
        print(f"Error: policy file not found: {args.policy}", file=sys.stderr)
        return 1
    except (ValueError, yaml.YAMLError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.command == "check":
        verdict = policy.check(args.action)
        print(verdict.value)
        return 0 if verdict is Verdict.ALLOWED else 1

    elif args.command == "batch":
        try:
            with open(args.file) as fh:
                actions = [line.strip() for line in fh if line.strip()]
        except FileNotFoundError:
            print(f"Error: action file not found: {args.file}", file=sys.stderr)
            return 1

        results = policy.check_batch(actions)
        for action, verdict in zip(actions, results):
            print(f"{action:30s} {verdict.value}")
        return 0

    elif args.command == "list":
        sections = [("allow", policy.allow), ("ask", policy.ask), ("block", policy.block)]
        for name, rules in sections:
            if args.section and args.section != name:
                continue
            if not rules:
                continue
            print(f"[{name}]")
            for rule in sorted(rules):
                print(f"  {rule}")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
