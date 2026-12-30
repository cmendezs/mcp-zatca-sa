"""KSA header fields on the invoice model and computed totals."""

from decimal import Decimal

import pytest
from conftest import invoice_data
from pydantic import ValidationError

from mcp_zatca_sa.models.invoice import ZatcaInvoice
from mcp_zatca_sa.models.totals import complete_totals


def make(**changes: object) -> ZatcaInvoice:
    return ZatcaInvoice.model_validate(complete_totals(invoice_data(**changes)))


@pytest.mark.parametrize(("code", "mode"), [("0100000", "clearance"), ("0200000", "reporting")])
def test_mode_follows_transaction_code(code: str, mode: str) -> None:
    assert make(transaction_code=code).mode == mode


@pytest.mark.parametrize("code", ["0300000", "010000", "01000002"])
def test_bad_transaction_code_is_rejected(code: str) -> None:
    with pytest.raises(ValidationError):
        make(transaction_code=code)


def test_totals_with_document_allowance() -> None:
    allowance = {"amount": "10.00", "reason": "discount", "tax_category": "S", "tax_rate": "15"}
    invoice = make(allowances_charges=[allowance | {"is_charge": False}])
    assert invoice.sum_of_line_net_amounts == Decimal("100.00")
    assert invoice.tax_exclusive_amount == Decimal("90.00")
    assert invoice.tax_total == Decimal("13.50")
    assert invoice.amount_due == Decimal("103.50")


def test_vat_rate_is_required_input() -> None:
    data = invoice_data()
    del data["line_items"][0]["tax_rate"]
    with pytest.raises(ValidationError):
        ZatcaInvoice.model_validate(complete_totals(data))
