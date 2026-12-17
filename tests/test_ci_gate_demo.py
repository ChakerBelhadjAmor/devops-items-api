"""Deliberately failing test: proves a red CI blocks the PR. Never merge this branch."""
import os  # unused import on purpose: ruff F401


def test_ci_gate_demo_fails():
    assert 1 == 2, "intentional failure to verify the CI gate"
