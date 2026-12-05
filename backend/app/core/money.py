"""Poisha helpers: BDT to poisha, formatting, safe sums.

Phase: 1
"""

from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal

POISHA_PER_BDT = 100
BDT_SYMBOL = "\u09f3"


def bdt_to_poisha(value: str | int | Decimal) -> int:
    """Convert a BDT amount to integer poisha. Floats are refused on purpose."""
    if isinstance(value, float) or isinstance(value, bool):
        raise TypeError("Money must be a str, int or Decimal, never a float")
    amount = Decimal(value)
    return int((amount * POISHA_PER_BDT).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def poisha_to_bdt(poisha: int) -> Decimal:
    if not isinstance(poisha, int) or isinstance(poisha, bool):
        raise TypeError("Poisha must be an int")
    return (Decimal(poisha) / POISHA_PER_BDT).quantize(Decimal("0.01"))


def format_bdt(poisha: int) -> str:
    """Format for display only, for example 125050 -> '\u09f31,250.50'."""
    amount = poisha_to_bdt(abs(poisha))
    sign = "-" if poisha < 0 else ""
    return f"{sign}{BDT_SYMBOL}{amount:,.2f}"


def sum_poisha(values: Iterable[int]) -> int:
    total = 0
    for value in values:
        if not isinstance(value, int) or isinstance(value, bool):
            raise TypeError("Poisha must be an int")
        total += value
    return total


def format_tk(poisha: int) -> str:
    """The display string the site shows: 125000 -> 'Tk 1,250', 125050 -> 'Tk 1,250.50'."""
    amount = poisha_to_bdt(abs(poisha))
    sign = "-" if poisha < 0 else ""
    whole = f"{amount:,.2f}"
    if whole.endswith(".00"):
        whole = whole[:-3]
    return f"{sign}Tk {whole}"
