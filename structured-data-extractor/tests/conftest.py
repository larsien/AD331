import json
from copy import deepcopy
from pathlib import Path

import pytest

SAMPLES = Path(__file__).resolve().parents[1] / "samples"

GOLDEN = {
    "invoice_number": "INV-2024-010",
    "vendor_name": "NORTHLINE OFFICE SUPPLY",
    "invoice_date": "2024-10-12",
    "currency": "USD",
    "line_items": [
        {"description": "Archival folders", "quantity": 2, "unit_price": "125.00", "line_total": "250.00"},
        {"description": "Desk lamp", "quantity": 1, "unit_price": "75.00", "line_total": "75.00"},
    ],
    "subtotal": "325.00",
    "tax": "26.00",
    "grand_total": "351.00",
}


class ScriptedProvider:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.requests = []

    def generate(self, prompt, schema):
        self.requests.append((prompt, schema))
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response if isinstance(response, str) else json.dumps(response)


@pytest.fixture
def golden():
    return deepcopy(GOLDEN)
