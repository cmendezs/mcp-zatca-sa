"""Regressions: prepayment quantity, EN 16931 rules, totals and QR content."""

from __future__ import annotations

from typing import Any

import pytest
from conftest import invoice_data

from mcp_zatca_sa.tools.invoice import sa__build_invoice, sa__validate_invoice
from mcp_zatca_sa.utils import qr, stamp

_PREPAYMENT = {
    "invoice_id": "A-1",
    "issue_date": "2027-01-01",
    "issue_time": "09:00:00",
    "taxable_amount": "40.00",
    "tax_amount": "6.00",
    "tax_rate": "15",
}
_INCLUSIVE = '<cbc:TaxInclusiveAmount currencyID="SAR">115.00'


@pytest.fixture
def no_sdk(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ZATCA_SDK_PATH", raising=False)


def build(**changes: Any) -> str:
    return str(sa__build_invoice(invoice_data(**changes))["xml"])


def rules(report: dict[str, Any], severity: str | None = None) -> set[str]:
    return {
        f["rule_id"]
        for stage in report["stages"]
        for f in stage["findings"]
        if severity in (None, f["severity"])
    }


def integrity_messages(report: dict[str, Any]) -> list[str]:
    return [
        f["message"]
        for stage in report["stages"]
        if stage["stage"] == "integrity"
        for f in stage["findings"]
    ]


def test_prepayment_quantity_is_not_the_text_zero() -> None:
    xml = build(prepayments=[_PREPAYMENT])
    assert '<cbc:InvoicedQuantity unitCode="PCE">0.00</cbc:InvoicedQuantity>' in xml


@pytest.mark.parametrize(
    ("before", "after", "rule"),
    [
        (_INCLUSIVE, '<cbc:TaxInclusiveAmount currencyID="SAR">1.00', "BR-CO-15"),
        ("<cbc:ID>1</cbc:ID>", "<cbc:ID>1234567</cbc:ID>", "BR-KSA-F-06-C17"),
        (_INCLUSIVE, '<cbc:TaxInclusiveAmount currencyID="SAR">abc', "SA-AMOUNT-FORMAT"),
        ("<cbc:ID>T-1</cbc:ID>", "", "BR-02"),
    ],
    ids=["BR-CO-15", "BR-KSA-F-06-C17", "not-a-number", "BR-02"],
)  # fmt: skip
def test_en16931_rules_without_the_sdk(no_sdk: None, before: str, after: str, rule: str) -> None:
    xml = build()
    assert before in xml
    report = sa__validate_invoice(xml.replace(before, after))
    assert not report["valid"]
    assert rule in rules(report)


def test_vat_total_differing_from_the_breakdown(no_sdk: None) -> None:
    amount = '<cbc:TaxAmount currencyID="SAR">15.00</cbc:TaxAmount>'
    head, tail = build().split("<cac:TaxSubtotal>", 1)
    at = head.rindex(amount)
    head = head[:at] + amount.replace("15.00", "1.00") + head[at + len(amount) :]
    report = sa__validate_invoice(head + "<cac:TaxSubtotal>" + tail)
    assert "BR-CO-14" in rules(report, "error")


def test_invoice_without_lines_is_invalid(no_sdk: None) -> None:
    xml = build()
    start, end = xml.index("<cac:InvoiceLine>"), xml.index("</cac:InvoiceLine>")
    report = sa__validate_invoice(xml[:start] + xml[end + len("</cac:InvoiceLine>") :])
    assert report["status"] == "invalid"
    assert "BR-16" in rules(report, "error")


def test_category_rate_is_checked(no_sdk: None) -> None:
    xml = build().replace("<cbc:ID>S</cbc:ID>", "<cbc:ID>Z</cbc:ID>")
    assert {"BR-Z-05", "BR-Z-09"} <= rules(sa__validate_invoice(xml), "error")


def test_correct_invoice_without_the_sdk_is_not_verified(no_sdk: None) -> None:
    report = sa__validate_invoice(build())
    assert report["status"] == "not_verified"
    assert report["valid"] is False
    assert report["compliant_with_implemented_ksa_rules"] is False
    assert not rules(report)
    stages = {s["stage"]: s["status"] for s in report["stages"]}
    assert stages["en16931"] == "unavailable"
    assert stages["en16931_rules"] == "passed"


@pytest.mark.parametrize(
    "changes",
    [
        {"tax_total": "1.00"},
        {"tax_inclusive_amount": "1.00"},
        {"amount_due": "1.00"},
        {"sum_of_line_net_amounts": "1.00"},
        {"tax_exclusive_amount": "1.00"},
        {"charges_total": "1.00"},
        {"allowances_total": "1.00"},
        {"prepayments": [_PREPAYMENT], "prepaid_amount": "1.00"},
    ],
    ids=lambda changes: list(changes)[-1],
)
def test_totals_that_do_not_add_up_are_refused(changes: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="do not add up"):
        build(**changes)


def _replace_qr(xml: str, changes: dict[int, bytes | None]) -> str:
    old = qr.embedded(xml)
    values = qr.decode(old)
    for tag, value in changes.items():
        if value is None:
            del values[tag]
        else:
            values[tag] = value
    return xml.replace(old, qr.encode(values))


def _with_qr(xml: str, changes: dict[int, bytes | None]) -> str:
    """The unsigned invoice with an embedded QR code."""
    reference = (
        "<cac:AdditionalDocumentReference><cbc:ID>QR</cbc:ID><cac:Attachment>"
        '<cbc:EmbeddedDocumentBinaryObject mimeCode="text/plain">'
        f"{qr.encode(qr.invoice_values(xml))}"
        "</cbc:EmbeddedDocumentBinaryObject></cac:Attachment></cac:AdditionalDocumentReference>"
    )
    marker = "<cac:AccountingSupplierParty>"
    return _replace_qr(xml.replace(marker, reference + marker), changes)


_FORGED: list[dict[int, bytes | None]] = [
    {1: b"Evil Ltd"},
    {2: b"399999999900003"},
    {3: b"2020-01-01T00:00:00"},
    {4: b"1.00"},
    {5: b"0.10"},
    {1: None},
    {5: None},
]


@pytest.mark.parametrize("changes", _FORGED, ids=str)
def test_qr_of_a_stamped_invoice_must_match(
    pem: tuple[bytes, bytes], changes: dict[int, bytes | None]
) -> None:
    signed = stamp.stamp(build(transaction_code="0200000"), *pem)[0].decode()
    report = sa__validate_invoice(_replace_qr(signed, changes))
    assert report["status"] == "invalid"
    tag = next(iter(changes))
    assert any(m.startswith(f"QR tag {tag} ") for m in integrity_messages(report))


@pytest.mark.parametrize("changes", _FORGED, ids=str)
def test_qr_of_an_unsigned_invoice_must_match(changes: dict[int, bytes | None]) -> None:
    report = sa__validate_invoice(_with_qr(build(), changes))
    assert report["status"] == "invalid"
    assert integrity_messages(report)


def test_qr_tag_4_is_the_amount_due() -> None:
    xml = build(prepayments=[_PREPAYMENT])
    assert qr.invoice_values(xml)[4] == b"69.00"
    report = sa__validate_invoice(_with_qr(xml, {4: b"115.00"}))
    assert any(m.startswith("QR tag 4 ") for m in integrity_messages(report))


def test_qr_accepts_equal_amounts_and_a_z_suffix() -> None:
    xml = build()
    moment = qr.invoice_values(xml)[3]
    report = sa__validate_invoice(_with_qr(xml, {3: moment + b"Z", 4: b"115", 5: b"15.0"}))
    assert not integrity_messages(report)
