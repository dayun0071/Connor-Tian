from decimal import Decimal
from pydantic import BaseModel, Field, field_validator, ConfigDict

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