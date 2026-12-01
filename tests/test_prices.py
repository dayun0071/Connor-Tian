from decimal import Decimal

import pytest

from portfolio_tracker.errors import AssetNotFoundError, InvalidPriceError
from portfolio_tracker.services.asset_service import add_asset
from portfolio_tracker.services.price_service import (
    get_current_price,
    set_current_price,
)


def test_new_asset_has_no_current_price(existing_asset):
    assert get_current_price(existing_asset.ticker) is None


@pytest.mark.parametrize(
    "price",
    [Decimal("0"), Decimal("1.23456"), Decimal("123.4567")],
)
def test_current_price_accepts_finite_nonnegative_decimals(
    existing_asset, price,
):
    set_current_price("  aapl  ", price)

    assert get_current_price(" AaPl ") == price


def test_replacing_a_price_keeps_other_prices_and_database_unchanged(
    existing_asset, app_snapshot,
):
    add_asset("MSFT", "Microsoft")
    set_current_price("AAPL", Decimal("100"))
    set_current_price("MSFT", Decimal("200"))
    before = app_snapshot()

    set_current_price("AAPL", Decimal("125"))

    assert get_current_price("AAPL") == Decimal("125")
    assert get_current_price("MSFT") == Decimal("200")
    assert app_snapshot()["tables"] == before["tables"]


@pytest.mark.parametrize(
    "price",
    [
        Decimal("-1"),
        Decimal("NaN"),
        Decimal("sNaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
        1.0,
        True,
        "100",
        None,
    ],
)
def test_invalid_price_keeps_previous_price_and_all_other_state(
    existing_asset, app_snapshot, price,
):
    set_current_price(existing_asset.ticker, Decimal("100"))
    before = app_snapshot()

    with pytest.raises(InvalidPriceError):
        set_current_price(existing_asset.ticker, price)

    assert app_snapshot() == before


def test_setting_price_for_unknown_asset_leaves_state_unchanged(
    existing_asset, app_snapshot,
):
    before = app_snapshot()

    with pytest.raises(AssetNotFoundError):
        set_current_price("MISSING", Decimal("100"))

    assert app_snapshot() == before


def test_reading_price_for_unknown_asset_leaves_state_unchanged(
    existing_asset, app_snapshot,
):
    before = app_snapshot()

    with pytest.raises(AssetNotFoundError):
        get_current_price("MISSING")

    assert app_snapshot() == before