"""Building, parsing and the KSA rules."""

from typing import Any

import pytest
from conftest import invoice_data

from mcp_zatca_sa.standards.ubl import ZatcaUBLParser, ZatcaUBLSerializer
from mcp_zatca_sa.tools.invoice import sa__build_invoice, sa__parse_invoice
from mcp_zatca_sa.validators import ksa

_NOTE: dict[str, Any] = {
    "preceding_invoice_reference": "T-0",
    "issuance_reason": "Goods returned",
}
_PREPAYMENT = {
    "invoice_id": "A-1",
    "issue_date": "2027-01-01",
    "issue_time": "09:00:00",
    "taxable_amount": "40.00",
    "tax_amount": "6.00",
    "tax_rate": "15",
}
_EXPORT = {
    "transaction_code": "0100100",
    "line_items": [
        {
            "name": "Item",
            "quantity": "1",
            "unit_code": "PCE",
            "unit_price": "100.00",
            "tax_category": "Z",
            "tax_rate": "0",
        }
    ],
    "exemptions": {"Z": {"code": "VATEX-SA-32", "reason": "Export of goods"}},
}


def failures(xml: str) -> set[str]:
    return {rule for rule, _, _ in ksa.check(xml)}


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"invoice_type_code": "381", **_NOTE},
        {"invoice_type_code": "383", **_NOTE},
        {"prepayments": [_PREPAYMENT]},
        {"currency_code": "USD", "tax_total_sar": "56.25"},
        _EXPORT,
    ],
    ids=["invoice", "credit", "debit", "prepayment", "foreign-currency", "export"],
)
def test_built_document_breaks_no_rule(changes: dict[str, Any]) -> None:
    result = sa__build_invoice(invoice_data(**changes))
    assert failures(result["xml"]) == set()
    assert "<Invoice " in result["xml"]


def test_round_trip() -> None:
    xml = sa__build_invoice(invoice_data(prepayments=[_PREPAYMENT]))["xml"].encode()
    first = ZatcaUBLParser().parse(xml)
    again = ZatcaUBLParser().parse(ZatcaUBLSerializer().serialize(first))
    assert first == again
    assert first.prepayments[0].invoice_id == "A-1"
    assert sa__parse_invoice(xml.decode())["mode"] == "clearance"


def test_prepayment_reduces_amount_due() -> None:
    xml = sa__build_invoice(invoice_data(prepayments=[_PREPAYMENT]))["xml"]
    assert '<cbc:PayableAmount currencyID="SAR">69.00</cbc:PayableAmount>' in xml


def test_foreign_currency_needs_the_sar_total() -> None:
    with pytest.raises(ValueError, match="tax_total_sar"):
        sa__build_invoice(invoice_data(currency_code="USD"))


@pytest.mark.parametrize(
    ("before", "after", "rule"),
    [
        ("reporting:1.0", "reporting:2.0", "BR-KSA-EN16931-01"),
        ('name="0100000"', 'name="0300000"', "BR-KSA-06"),
        (">388</cbc:InvoiceTypeCode>", ">999</cbc:InvoiceTypeCode>", "BR-KSA-05"),
        ("300000000000003", "123", "BR-KSA-40"),
        ('schemeID="CRN"', 'schemeID="XXX"', "BR-KSA-08"),
        ("<cbc:BuildingNumber>1234", "<cbc:BuildingNumber>12", "BR-KSA-37"),
        ("<cbc:Percent>15.00", "<cbc:Percent>7.00", "BR-KSA-84"),
        ("<cbc:TaxCurrencyCode>SAR", "<cbc:TaxCurrencyCode>USD", "BR-KSA-EN16931-02"),
        ("<cbc:PaymentMeansCode>10", "<cbc:PaymentMeansCode>99", "BR-KSA-16"),
        ('<cbc:RoundingAmount currencyID="SAR">115.00', '<cbc:RoundingAmount currencyID="SAR">1.00',
         "BR-KSA-51"),
        ('<cbc:PriceAmount currencyID="SAR">', '<cbc:PriceAmount currencyID="USD">',
         "BR-KSA-CL-02"),
    ],
)  # fmt: skip
def test_broken_document_is_reported(before: str, after: str, rule: str) -> None:
    xml = sa__build_invoice(invoice_data())["xml"]
    assert before in xml
    assert rule in failures(xml.replace(before, after, 1))


def test_credit_note_needs_reason_and_reference() -> None:
    xml = sa__build_invoice(invoice_data(invoice_type_code="381"))["xml"]
    assert {"BR-KSA-17", "BR-KSA-56"} <= failures(xml)


def test_rule_list_matches_the_code() -> None:
    assert len(set(ksa.RULES)) == len(ksa.RULES)
    assert not set(ksa.RULES) & set(ksa.NOT_IMPLEMENTED)
