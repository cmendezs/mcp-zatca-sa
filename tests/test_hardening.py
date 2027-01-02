"""Refused input, golden documents and the edge cases of the KSA rules."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from conftest import invoice_data

from mcp_zatca_sa.standards.ubl import ZatcaUBLParser, ZatcaUBLSerializer
from mcp_zatca_sa.tools.invoice import sa__build_invoice, sa__parse_invoice
from mcp_zatca_sa.validators import ksa, official, pipeline

_FIXTURES = Path(__file__).parent / "fixtures"
_FIXED = {"invoice_date": "2026-03-01", "issue_time": "10:00:00", "delivery_date": "2026-03-01"}


def _line(**changes: Any) -> dict[str, Any]:
    return {
        "name": "Item",
        "quantity": "2",
        "unit_code": "PCE",
        "unit_price": "50.00",
        "tax_category": "S",
        "tax_rate": "15",
    } | changes


def _extra(is_charge: bool, amount: str, **changes: Any) -> dict[str, Any]:
    return {
        "is_charge": is_charge,
        "amount": amount,
        "reason": "Freight" if is_charge else "Discount",
        "tax_category": "S",
        "tax_rate": "15",
    } | changes


_EXPORT: dict[str, Any] = {
    "transaction_code": "0100100",
    "line_items": [_line(tax_category="Z", tax_rate="0")],
    "exemptions": {"Z": {"code": "VATEX-SA-32", "reason": "Export of goods"}},
}
_GOLDEN: dict[str, dict[str, Any]] = {
    "charges": {
        "line_items": [_line(line_allowances=[_extra(True, "10.00"), _extra(False, "5.00")])],
        "allowances_charges": [_extra(True, "20.00"), _extra(False, "8.00")],
    },
    "prepayment_386": {"invoice_type_code": "386"},
    "export": _EXPORT,
}


def _build(**changes: Any) -> str:
    return str(sa__build_invoice(invoice_data(**_FIXED, **changes))["xml"])


def _rules(xml: str) -> set[str]:
    return {rule for rule, _, _ in ksa.check(xml)}


@pytest.mark.parametrize("name", _GOLDEN)
def test_golden_document(name: str) -> None:
    xml = _build(**_GOLDEN[name])
    assert xml == (_FIXTURES / f"{name}.xml").read_text(encoding="utf-8").rstrip("\n")
    assert _rules(xml) == set()


def test_charges_reach_the_totals() -> None:
    model = ZatcaUBLParser().parse(_build(**_GOLDEN["charges"]).encode())
    assert model.line_items[0].line_net_amount == Decimal("105.00")
    assert model.charges_total == Decimal("20.00")
    assert model.allowances_total == Decimal("8.00")
    assert model.tax_exclusive_amount == Decimal("117.00")
    assert model.amount_due == Decimal("134.55")


def test_export_with_buyer_vat_has_no_finding() -> None:
    """Current behaviour: the ZATCA SDK 3.4.9 stylesheet has no rule for this case."""
    assert invoice_data()["buyer"]["vat_id"]
    assert _rules(_build(**_EXPORT)) == set()


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        (
            {"line_items": [_line(line_net_amount="100.005"), _line(line_net_amount="100.005")]},
            "line_items[1].line_net_amount",
        ),
        (
            {"line_items": [_line(line_allowances=[_extra(True, "100.005")])]},
            "line_items[0].line_allowances[0].amount",
        ),
        (
            {"allowances_charges": [_extra(True, "1.00", base_amount=100.005)]},
            "allowances_charges[0].base_amount",
        ),
        ({"rounding_amount": "0.005"}, "rounding_amount"),
        ({"line_items": [_line(tax_rate="15.005")]}, "line_items[0].tax_rate"),
        (
            {
                "prepayments": [
                    {
                        "invoice_id": "A-1",
                        "issue_date": "2026-01-01",
                        "issue_time": "09:00:00",
                        "taxable_amount": "40.001",
                        "tax_amount": "6.00",
                        "tax_rate": "15",
                    }
                ]
            },
            "prepayments[0].taxable_amount",
        ),
    ],
)
def test_extra_decimals_are_refused(changes: dict[str, Any], field: str) -> None:
    with pytest.raises(ValueError) as error:
        _build(**changes)
    assert "More than 2 decimals" in str(error.value)
    assert field in str(error.value)


def test_unit_price_quantity_and_trailing_zeros_are_accepted() -> None:
    xml = _build(
        line_items=[_line(quantity="1.0005", unit_price="100.005")], rounding_amount="0.10"
    )
    assert ">100.005</cbc:PriceAmount>" in xml
    assert _build(line_items=[_line(line_net_amount="100.0000")])


def test_serializer_refuses_extra_decimals() -> None:
    model = ZatcaUBLParser().parse(_build().encode())
    model.amount_due = Decimal("115.001")
    with pytest.raises(ValueError, match="amount_due"):
        ZatcaUBLSerializer().serialize(model)


@pytest.mark.parametrize(
    ("changes", "path"),
    [
        (
            {"line_items": [_line(line_charges=[_extra(True, "10.00")])]},
            "line_items[0].line_charges",
        ),
        ({"invoice_note": "x"}, "invoice_note"),
        ({"seller": invoice_data()["seller"] | {"vat_number": "1"}}, "seller.vat_number"),
        ({"exemptions": {"Z": {"code_reason": "x"}}}, "exemptions.Z.code_reason"),
        ({"exemptions": {"z": {"code": "VATEX-SA-32"}}}, "exemptions.z"),
    ],
)
def test_unknown_fields_are_refused(changes: dict[str, Any], path: str) -> None:
    with pytest.raises(ValueError) as error:
        _build(**changes)
    assert "Unknown fields" in str(error.value)
    assert path in str(error.value)


def test_parsed_invoice_can_be_built_again() -> None:
    xml = _build(**_GOLDEN["charges"])
    assert sa__build_invoice(sa__parse_invoice(xml))["xml"] == xml


@pytest.mark.parametrize(("category", "rule"), [("E", "BR-KSA-23"), ("Z", "BR-KSA-69")])
def test_missing_exemption_code_is_reported(category: str, rule: str) -> None:
    xml = _build(line_items=[_line(tax_category=category, tax_rate="0")])
    assert rule in _rules(xml)


def test_prepaid_mismatch_is_reported() -> None:
    advance = {
        "invoice_id": "A-1",
        "issue_date": "2026-01-01",
        "issue_time": "09:00:00",
        "taxable_amount": "40.00",
        "tax_amount": "6.00",
        "tax_rate": "15",
    }
    xml = _build(prepayments=[advance]).replace(
        '<cbc:PrepaidAmount currencyID="SAR">46.00', '<cbc:PrepaidAmount currencyID="SAR">10.00'
    )
    assert "BR-KSA-80" in _rules(xml)


@pytest.mark.parametrize(("length", "reported"), [(1000, False), (1001, True)])
def test_oversized_qr_is_reported(length: int, reported: bool) -> None:
    reference = (
        "<cac:AdditionalDocumentReference><cbc:ID>QR</cbc:ID><cac:Attachment>"
        f'<cbc:EmbeddedDocumentBinaryObject mimeCode="text/plain">{"A" * length}'
        "</cbc:EmbeddedDocumentBinaryObject></cac:Attachment></cac:AdditionalDocumentReference>"
    )
    xml = _build().replace(
        "<cac:AccountingSupplierParty>", reference + "<cac:AccountingSupplierParty>"
    )
    assert ("BR-CL-KSA-14" in _rules(xml)) is reported


def _stylesheet(rules: tuple[str, ...]) -> str:
    """A stylesheet that fails every document and names *rules*."""
    names = "".join(f'<xsl:variable name="v{i}" id="{r}"/>' for i, r in enumerate(rules))
    return (
        '<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform" '
        'xmlns:svrl="http://purl.oclc.org/dsdl/svrl">'
        f'<xsl:template match="/">{names}<svrl:schematron-output>'
        '<svrl:failed-assert id="BR-TEST" flag="fatal"><svrl:text>no</svrl:text>'
        "</svrl:failed-assert></svrl:schematron-output></xsl:template></xsl:stylesheet>"
    )


@pytest.mark.parametrize(
    ("rules", "status", "valid"),
    [
        (ksa.RULES, "stale", True),
        (ksa.RULES + ksa.NOT_IMPLEMENTED, "failed", False),
    ],
    ids=["outdated", "current"],
)
def test_outdated_schematron_never_blocks(
    rules: tuple[str, ...],
    status: str,
    valid: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "20210819_ZATCA_E-invoice_Validation_Rules.xsl").write_text(_stylesheet(rules))
    monkeypatch.setenv(official.ENV_VAR, str(tmp_path))
    report = pipeline.validate(_build())
    stage = next(s for s in report["stages"] if s["stage"] == "zatca_schematron")
    assert stage["status"] == status
    assert (report["status"] != "invalid") is valid
    assert not report["valid"]  # the other SDK files are absent
    assert any(f["rule_id"] == "BR-TEST" for f in stage["findings"])
    assert not report["compliant_with_implemented_ksa_rules"]


def test_every_rule_id_is_listed_once() -> None:
    ids = ksa.RULES + ksa.NOT_IMPLEMENTED
    assert len(set(ids)) == len(ids) == 144
