# AI prompt and audit log

## Initial generation instruction and output

The implementation started from the user's Week 2 assignment prompt. The exact excerpt that directed the first schema draft was:

> Include invoice number regex validation, vendor name, ISO-8601 invoice date, positive integer quantities, positive unit prices, nonnegative monetary amounts, nonempty line items, and USD/EUR/GBP currency enums. Use Decimal for monetary calculations. Explicitly normalize supported currency and date formats, including “$1,249.50” and “12th of Oct, 2024”, without silently accepting ambiguous values.

The assistant first wrote and ran a minimal Pydantic draft to check the default coercion behavior before completing the contract. Its relevant declarations were:

```python
class LineItem(BaseModel):
    quantity: int = Field(gt=0)
    unit_price: Decimal = Field(gt=0)
    line_total: Decimal = Field(ge=0)


class InvoiceExtraction(BaseModel):
    invoice_date: date
    line_items: list[LineItem] = Field(min_length=1)
```

The draft ran `InvoiceExtraction.model_validate` with invoice date `"1728691200"` and quantity `True`. The observed output was:

```json
{"invoice_date":"2024-10-12","line_items":[{"quantity":1,"unit_price":"2.50","line_total":"2.50"}]}
```

The initial model code and output above are from that local probe. The complete system and user messages and the raw model output for the actual Ollama integration are saved in the live exchange. [Baseline run](evidence/audit-baseline.log) · [Initial Ollama prompt and output](evidence/ollama-live.json)

## Defect 1 · Boolean quantity was accepted

**Before.** `quantity: int = Field(gt=0)` treated `True` as the positive integer 1.

**After.**

```python
quantity: int = Field(strict=True, gt=0, le=1_000_000)
```

The regression test rejects Boolean, string, float, and fractional quantity inputs. [Quantity regression](tests/test_extraction.py)

## Defect 2 · Timestamp string was accepted as an invoice date

**Before.** `invoice_date: date` converted a numeric string to a calendar date without establishing that the source used an invoice date format.

**After.**

```python
@field_validator("invoice_date", mode="before")
@classmethod
def parse_date(cls, value: object) -> date:
    return normalize_date(value)
```

`normalize_date` admits explicit ISO calendar dates and English ordinal dates with valid suffixes and months. The regression test rejects numeric epochs, slash dates, date-time strings, impossible dates, and invalid suffixes. [Date regression](tests/test_extraction.py) · [Final date validator](models.py)

## Additional audit checks

| Risk reviewed | Final implementation and verification |
| --- | --- |
| Pydantic API compatibility | Models use v2 field/model validators, `model_validate`, `model_json_schema`, and `model_dump`. The baseline probe also used v2. |
| Excessive retry context | Independent corrective messages cap the source excerpts, previous payload, error details, and total user prompt. A test uses an escape-heavy document and a large invalid field. |
| Unsafe fallback acceptance | Repair may change comma separators only. The same complete model validates the result. Tests cover missing business values, duplicate keys, and negative tax after a valid syntax repair. |
| Floating-point precision | JSON numbers are decoded as `Decimal`. Monetary fields reject Python floats and reconciliation uses an inclusive Decimal tolerance. Both signs at exactly 0.02 are tested for every reconciliation rule. |
| Retry limits | The budget is checked before dispatch. Tests assert one call with reflection disabled, two on recovery, and four when exhausted, including the expected exponential delays. |
| Document instruction injection | System instructions and JSON-encoded document data are sent as separate messages. The transport test inspects the native `format` field, the instruction/data separation, and the absence of provider tools. This test verifies request construction. |

The audit results reflect automated checks and browser sessions run by the assistant. Human sign-off is pending.
