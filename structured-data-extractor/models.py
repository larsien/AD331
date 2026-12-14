"""Invoice contract and exact monetary reconciliation."""
import re
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError, field_validator, model_validator
from pydantic_core import PydanticCustomError

TOLERANCE = Decimal("0.02")
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP"}
AMOUNT = re.compile(r"(?P<symbol>[$€£])?\s*(?P<number>-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]{1,2})?)")


class Currency(StrEnum):
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"


def normalize_date(value: object) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str):
        value = value.strip()
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            return date.fromisoformat(value)
        match = re.fullmatch(r"([0-9]{1,2})(st|nd|rd|th) of ([a-z]{3}), ([0-9]{4})", value.lower())
        if match:
            day, suffix, month, year = match.groups()
            number = int(day)
            expected = "th" if 11 <= number % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
            if suffix == expected and month in MONTHS:
                return date(int(year), MONTHS.index(month) + 1, number)
    raise ValueError("Use YYYY-MM-DD or an English ordinal date such as 12th of Oct, 2024")


def normalize_amount(value: object) -> object:
    if type(value) in (Decimal, int):
        return value
    if isinstance(value, str):
        match = AMOUNT.fullmatch(value.strip())
        if match:
            return Decimal(match["number"].replace(",", ""))
    raise ValueError("Use a decimal amount with optional thousands commas and a leading currency symbol")


Amount = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2), BeforeValidator(normalize_amount)]
UnitPrice = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2), BeforeValidator(normalize_amount)]


def mismatch(field: str, reported: Decimal, difference: Decimal) -> dict:
    return {
        "type": PydanticCustomError(
            "reconciliation", "Reported minus calculated is {difference}; allowed absolute difference is 0.02",
            {"difference": str(difference)},
        ),
        "loc": (field,),
        "input": reported,
    }


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LineItem(StrictModel):
    description: str = Field(min_length=1, max_length=240)
    quantity: int = Field(strict=True, gt=0, le=1_000_000)
    unit_price: UnitPrice
    line_total: Amount

    def difference(self) -> Decimal:
        return self.line_total - self.quantity * self.unit_price

    @model_validator(mode="after")
    def reconcile(self) -> "LineItem":
        difference = self.difference()
        if abs(difference) > TOLERANCE:
            raise ValidationError.from_exception_data(
                type(self).__name__, [mismatch("line_total", self.line_total, difference)]
            )
        return self


class InvoiceExtraction(StrictModel):
    invoice_number: str = Field(pattern=r"^[A-Z0-9][A-Z0-9-]{2,31}$")
    vendor_name: str = Field(min_length=1, max_length=160)
    invoice_date: date
    currency: Currency
    line_items: list[LineItem] = Field(min_length=1, max_length=100)
    subtotal: Amount
    tax: Amount
    grand_total: Amount

    @field_validator("invoice_date", mode="before")
    @classmethod
    def parse_date(cls, value: object) -> date:
        return normalize_date(value)

    @field_validator("currency", mode="before")
    @classmethod
    def parse_currency(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip().upper()
            return {"US$": "USD", "€": "EUR", "£": "GBP"}.get(value, value)
        return value

    @model_validator(mode="before")
    @classmethod
    def check_symbols(cls, data: object) -> object:
        if not isinstance(data, dict):
            return data
        currency = cls.parse_currency(data.get("currency"))
        fields = [((), data, ("subtotal", "tax", "grand_total"))]
        items = data.get("line_items")
        if isinstance(items, list):
            fields.extend(
                (("line_items", index), item, ("unit_price", "line_total"))
                for index, item in enumerate(items) if isinstance(item, dict)
            )
        errors = []
        for prefix, record, names in fields:
            for name in names:
                value = record.get(name)
                if isinstance(value, str) and value.strip()[:1] in SYMBOLS:
                    if SYMBOLS[value.strip()[0]] != currency:
                        errors.append({
                            "type": PydanticCustomError("currency_mismatch", "Amount symbol conflicts with invoice currency"),
                            "loc": (*prefix, name),
                            "input": value,
                        })
        if errors:
            raise ValidationError.from_exception_data(cls.__name__, errors)
        return data

    def differences(self) -> dict[str, Decimal]:
        return {
            "subtotal": self.subtotal - sum(item.line_total for item in self.line_items),
            "grand_total": self.grand_total - (self.subtotal + self.tax),
        }

    @model_validator(mode="after")
    def reconcile(self) -> "InvoiceExtraction":
        errors = [
            mismatch(field, getattr(self, field), difference)
            for field, difference in self.differences().items()
            if abs(difference) > TOLERANCE
        ]
        if errors:
            raise ValidationError.from_exception_data(type(self).__name__, errors)
        return self


class Issue(StrictModel):
    loc: tuple[str | int, ...]
    msg: str
    type: str


class Attempt(StrictModel):
    number: int
    stage: Literal["initial", "reflection"]
    elapsed_ms: int
    errors: list[Issue]
    corrective_prompt: str | None = None


class ExtractionResult(StrictModel):
    status: Literal["SUCCESS", "RECOVERED", "DLQ_FAILED"]
    recovery_stage: Literal["initial", "reflection", "json_repair", "dlq"]
    invoice: InvoiceExtraction | None = None
    attempts: list[Attempt]
    repair_errors: list[Issue] = Field(default_factory=list)
    dlq_id: str | None = None
