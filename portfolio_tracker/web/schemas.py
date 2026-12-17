from decimal import Decimal
from pydantic import BaseModel, Field, field_validator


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