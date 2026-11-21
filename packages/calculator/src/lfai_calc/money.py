"""Money arithmetic helpers. Everything is Decimal; floats are rejected."""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
ONE = Decimal("1")
HUNDRED = Decimal("100")


def to_decimal(value: Decimal | int | str) -> Decimal:
    """Convert to Decimal. ``float`` is refused on purpose: 0.1 + 0.2 must never reach a claim."""
    if isinstance(value, float):
        raise TypeError("floats are not accepted; pass Decimal, int or str")
    return value if isinstance(value, Decimal) else Decimal(value)


def round_cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def round_tenge(value: Decimal) -> Decimal:
    return value.quantize(ONE, rounding=ROUND_HALF_UP)


def fmt_money(value: Decimal) -> str:
    """12 345,60 (space thousands separator, decimal comma) for formulas shown to humans."""
    text = f"{value:,.2f}".replace(",", " ").replace(".", ",")
    return text


def fmt_percent(value: Decimal) -> str:
    return f"{value.normalize():f}".replace(".", ",") + " %"


def fmt_date(value: date) -> str:
    return value.strftime("%d.%m.%Y")
