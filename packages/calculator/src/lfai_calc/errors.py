"""Calculator errors. Anything raised here means: a lawyer must calculate this by hand."""

from __future__ import annotations


class CalculationError(ValueError):
    """Invalid input (negative amount, payment before nothing is due, etc.)."""


class UnsupportedTermsError(CalculationError):
    """The contract uses terms this calculator deliberately does not guess (route to a lawyer)."""
