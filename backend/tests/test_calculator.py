from decimal import Decimal

import pytest

from apps.core.exceptions import InvalidInput
from apps.finance.calculator import SplitTerms, calculate_settlement

D = Decimal
STANDARD = SplitTerms(D("10"), D("60"), D("40"))


def test_example_from_specification():
    result = calculate_settlement(D("10000000"), D("2000000"), STANDARD)
    assert result.net_profit == D("8000000")
    assert result.admin_commission == D("800000")
    assert result.distributable_profit == D("7200000")
    assert result.artist_share == D("4320000")
    assert result.producer_share == D("2880000")


@pytest.mark.parametrize(("gross", "expenses"), [("0", "0"), ("1000000", "1000000"), ("1000000", "3000000")])
def test_no_distribution_without_profit(gross, expenses):
    result = calculate_settlement(D(gross), D(expenses), STANDARD)
    assert result.net_profit == D(gross) - D(expenses)
    assert not result.is_distributable
    assert result.admin_commission == result.artist_share == result.producer_share == 0


@pytest.mark.parametrize("net", ["1", "3", "7", "101", "1234567", "99999999999"])
@pytest.mark.parametrize("terms", [("10", "60"), ("12.5", "33.33"), ("0", "50"), ("100", "50"), ("7.77", "0")])
def test_split_never_loses_or_creates_money(net, terms):
    admin, artist = map(D, terms)
    result = calculate_settlement(D(net), D("0"), SplitTerms(admin, artist, D("100") - artist))
    parts = (result.admin_commission, result.artist_share, result.producer_share)
    assert sum(parts) == result.net_profit
    assert all(part >= 0 and part == part.to_integral_value() for part in parts)


@pytest.mark.parametrize(
    "percents",
    [("10", "60", "30"), ("10", "60", "50"), ("101", "60", "40"), ("-1", "60", "40"), ("10", "110", "-10")],
)
def test_invalid_percentages_are_rejected(percents):
    with pytest.raises(InvalidInput):
        SplitTerms(*map(D, percents))


def test_floats_and_tiyin_are_rejected():
    with pytest.raises(InvalidInput):
        calculate_settlement(10000000.0, D("0"), STANDARD)
    with pytest.raises(InvalidInput):
        calculate_settlement(D("100.5"), D("0"), STANDARD)
