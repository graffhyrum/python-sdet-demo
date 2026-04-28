"""Validation harness for contract, data, and release checks."""

from .diff import compare_rows
from .runner import ValidationHarness

__all__ = ["ValidationHarness", "compare_rows"]
