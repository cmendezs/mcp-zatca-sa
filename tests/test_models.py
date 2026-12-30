"""KSA header fields on the invoice model."""

from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from mcp_zatca_sa.models.invoice import ZatcaInvoice


def make(**changes: Any) -> ZatcaInvoice:
    address = {
        "line_one": "Test Street",
        "city": "Riyadh",
        "country_code": "SA",
        "postcode": "12345",
    }
    party = {"name": "Test Party", "address": address}
    data: dict[str, Any] = {
        "invoice_number": "T-1",
        "invoice_date": "2027-01-02",
        "issue_time": "10:00:00",
        "invoice_type_code": "388",
        "currency_code": "SAR",
        "uuid": "00000000-0000-0000-0000-000000000001",
        "transaction_code": "0100000",
        "invoice_counter_value": 1,
        "previous_invoice_hash": "placeholder",
        "seller": party,
        "buyer": party,
        "sum_of_line_net_amounts": Decimal("100.00"),
        "tax_exclusive_amount": Decimal("100.00"),
        "tax_total": Decimal("0.00"),
        "tax_inclusive_amount": Decimal("100.00"),
        "amount_due": Decimal("100.00"),
        "tax_lines": [
            {"category": "O", "rate": "0", "taxable_amount": "100.00", "tax_amount": "0.00"}
        ],
    }
    return ZatcaInvoice(**(data | changes))


@pytest.mark.parametrize(("code", "mode"), [("0100000", "clearance"), ("0200000", "reporting")])
def test_mode_follows_transaction_code(code: str, mode: str) -> None:
    assert make(transaction_code=code).mode == mode


@pytest.mark.parametrize("code", ["0300000", "010000", "01000002"])
def test_bad_transaction_code_is_rejected(code: str) -> None:
    with pytest.raises(ValidationError):
        make(transaction_code=code)
