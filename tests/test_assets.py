import pytest

from portfolio_tracker.errors import (
    AssetNotFoundError,
    DuplicateAssetError,
    InvalidAssetError,
)
from portfolio_tracker.services.asset_service import (
    add_asset,
    get_asset,
    list_assets,
)


def test_added_asset_can_be_found_by_normalized_ticker():
    add_asset(" aapl ", " Apple ")

    asset = get_asset(" aApL ")

    assert asset.ticker == "AAPL"
    assert asset.name == "Apple"

    assert [
        (item.ticker, item.name)
        for item in list_assets()
    ] == [("AAPL", "Apple")]


def test_duplicate_ticker_is_rejected_without_changing_state(
    existing_asset,
    app_snapshot,
):
    before = app_snapshot()

    with pytest.raises(DuplicateAssetError):
        add_asset(" aapl ", "Different name")

    assert app_snapshot() == before


def test_unknown_ticker_is_rejected_without_changing_state(
    existing_asset,
    app_snapshot,
):
    before = app_snapshot()

    with pytest.raises(AssetNotFoundError):
        get_asset("MISSING")

    assert app_snapshot() == before


@pytest.mark.parametrize(
    "ticker,name",
    [
        ("", "Test"),
        ("   ", "Test"),
        ("NEW", ""),
        ("NEW", "   "),
        ("X" * 33, "Test"),
        ("NEW", "N" * 121),
    ],
)
def test_invalid_asset_details_are_rejected_without_changing_state(
    existing_asset,
    app_snapshot,
    ticker,
    name,
):
    before = app_snapshot()

    with pytest.raises(InvalidAssetError):
        add_asset(ticker, name)

    assert app_snapshot() == before