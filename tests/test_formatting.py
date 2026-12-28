import pytest

from formatting import format_price_cl, format_qty, parse_price, parse_qty


@pytest.mark.parametrize("text, expected", [
    ("1500", 1500), ("1.500", 1500), ("$1.234.567", 1234567),
    ("1680.67", 1680.67), ("1680,67", 1680.67), ("1.680,67", 1680.67), ("0", 0),
])
def test_parse_price(text, expected):
    assert parse_price(text) == expected


@pytest.mark.parametrize("text", ["", "abc", "-5", "nan", "inf", "1e5", "1.50.0"])
def test_parse_price_rejects_invalid(text):
    with pytest.raises(ValueError):
        parse_price(text)


def test_quantities():
    # En una cantidad el punto siempre es decimal: 1.500 kg es un kilo y medio
    assert parse_qty("1.500") == parse_qty("1,5") == 1.5
    assert [format_qty(q) for q in (2, 2.0, 1.5, 2.25)] == ["2", "2", "1.5", "2.25"]


def test_format_price():
    assert format_price_cl(1234567.0) == "$1.234.567"
