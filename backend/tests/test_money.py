from decimal import Decimal

import pytest

from app.core.money import bdt_to_poisha, format_bdt, poisha_to_bdt, sum_poisha


def test_bdt_to_poisha() -> None:
    assert bdt_to_poisha("1250.50") == 125050
    assert bdt_to_poisha(10) == 1000
    assert bdt_to_poisha(Decimal("0.005")) == 1


def test_float_is_refused() -> None:
    with pytest.raises(TypeError):
        bdt_to_poisha(12.5)  # type: ignore[arg-type]


def test_poisha_to_bdt() -> None:
    assert poisha_to_bdt(125050) == Decimal("1250.50")
    assert poisha_to_bdt(5) == Decimal("0.05")


def test_format_bdt() -> None:
    assert format_bdt(125050) == "\u09f31,250.50"
    assert format_bdt(0) == "\u09f30.00"
    assert format_bdt(-500) == "-\u09f35.00"


def test_sum_poisha() -> None:
    assert sum_poisha([100, 250, 5]) == 355
    assert sum_poisha([]) == 0
    with pytest.raises(TypeError):
        sum_poisha([100, 1.5])  # type: ignore[list-item]
