from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DepositRequest(BaseModel):
    amount: Decimal = Field(
        gt=0,
        decimal_places=4,
        allow_inf_nan=False
    )

    @field_validator("amount", mode="before")
    @classmethod
    def check_value(cls, value):
        if not isinstance(value, str):
            raise ValueError("Value must be provided as text.")
        return value


class AssetRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    ticker: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=120)


class PortfolioRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    strategy: str = Field(min_length=1, max_length=255)

    @field_validator("name")
    @classmethod
    def validate_portfolio_name(cls, value):
        if value.startswith("/"):
            raise ValueError("Portfolio name cannot start with '/'.")
        return value


class TradeRequest(BaseModel):
    # The portfolio comes from the URL and the price comes from the supplier.
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    ticker: str = Field(min_length=1, max_length=32)
    quantity: Decimal = Field(gt=0, le=2**63 - 1, allow_inf_nan=False)

    @field_validator("quantity", mode="before")
    @classmethod
    def require_text(cls, value):
        if not isinstance(value, str):
            raise ValueError("Quantity must be provided as text.")
        return value.strip()

    @field_validator("quantity")
    @classmethod
    def require_whole_shares(cls, value):
        if value != value.to_integral_value():
            raise ValueError("Quantity must be a whole number of shares.")
        return value
