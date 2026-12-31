"""Every field the model accepts reaches the XML or is refused by name."""

from __future__ import annotations

import re
import typing
from typing import Any

import pytest
from conftest import invoice_data
from pydantic import BaseModel
from test_build import failures

from mcp_zatca_sa.models.invoice import ZatcaInvoice
from mcp_zatca_sa.standards.ubl import ZatcaUBLParser, ZatcaUBLSerializer
from mcp_zatca_sa.tools.invoice import sa__build_invoice, sa__parse_invoice
from mcp_zatca_sa.utils import stamp
from mcp_zatca_sa.validators import official

# Refused with an error instead of written.
_REFUSED = {("EN16931PaymentMeans", "creditor_id")}


def _party(name: str) -> dict[str, Any]:
    return {
        "name": name,
        "vat_id": "300000000000003",
        "other_id": f"ID{name}",
        "other_id_scheme": "OTH",
        "identifiers": [{"id": f"ID{name}", "scheme_id": "OTH", "scheme_name": "CR"}],
        "legal_registration_id": f"LEGAL{name}",
        "legal_registration_id_scheme": "0088",
        "electronic_address": f"{name}-endpoint",
        "electronic_address_scheme": "0088",
        "contact_name": f"{name} contact",
        "contact_phone": "+966500000000",
        "contact_email": f"{name}@example.test",
        "address": {
            "line_one": f"{name} street",
            "line_two": f"{name} second line",
            "building_number": "1234",
            "additional_number": "5678",
            "district": "District",
            "city": "Riyadh",
            "postcode": "12345",
            "region": "Region",
            "country_code": "SA",
        },
    }


def _allowance(is_charge: bool) -> dict[str, Any]:
    return {
        "is_charge": is_charge,
        "amount": "10.00",
        "base_amount": "100.00",
        "percentage": "10",
        "reason": "Reason",
        "reason_code": "95",
        "tax_category": "S",
        "tax_rate": "15",
    }


def _everything() -> dict[str, Any]:
    """An input that sets every field of every model."""
    return {
        "profile": "urn:example:profile",
        "business_process": "reporting:1.0",
        "invoice_number": "INV-1",
        "invoice_date": "2026-03-01",
        "issue_time": "10:00:00Z",
        "invoice_type_code": "381",
        "transaction_code": "0100000",
        "currency_code": "USD",
        "vat_accounting_currency_code": "SAR",
        "document_uuid": "00000000-0000-0000-0000-000000000002",
        "buyer_reference": "BUYER-REF",
        "purchase_order_reference": "PO-1",
        "contract_reference": "CONTRACT-1",
        "project_reference": "PROJECT-1",
        "note": "A note",
        "delivery_date": "2026-03-01",
        "supply_end_date": "2026-03-02",
        "billing_period_start": "2026-02-01",
        "billing_period_end": "2026-02-28",
        "due_date": "2026-04-01",
        "preceding_invoice_reference": "INV-0",
        "preceding_invoice_date": "2026-01-15",
        "issuance_reason": "Goods returned",
        "payment_terms": "30 days",
        "payment_means": {
            "type_code": "30",
            "iban": "SA0000000000000000000000",
            "bic": "TESTSARI",
            "account_name": "Account",
            "payment_id": "PAY-1",
            "mandate_reference": "MANDATE-1",
            "debited_account_id": "SA1111111111111111111111",
        },
        "seller": _party("seller"),
        "buyer": _party("buyer"),
        "invoice_counter_value": 7,
        "previous_invoice_hash": "aGFzaA==",
        "line_items": [
            {
                "line_id": "1",
                "name": "Item",
                "description": "Item description",
                "quantity": "4",
                "unit_code": "PCE",
                "unit_price": "100.00",
                "unit_price_base_quantity": "2",
                "line_net_amount": "200.00",
                "tax_category": "S",
                "tax_rate": "15",
                "buyer_accounting_reference": "COST-1",
                "seller_article_id": "SELLER-ART",
                "buyer_article_id": "BUYER-ART",
                "standard_article_id": "04012345123456",
                "standard_article_id_scheme": "0160",
                "line_allowances": [_allowance(True), _allowance(False)],
            }
        ],
        "allowances_charges": [_allowance(True), _allowance(False)],
        "tax_lines": [
            {
                "category": "S",
                "rate": "15",
                "taxable_amount": "200.00",
                "tax_amount": "30.00",
                "exemption_reason": "Reason text",
                "exemption_reason_code": "CODE",
            }
        ],
        "prepayments": [
            {
                "invoice_id": "ADV-1",
                "uuid": "00000000-0000-0000-0000-000000000003",
                "issue_date": "2026-01-01",
                "issue_time": "09:00:00",
                "taxable_amount": "40.00",
                "tax_amount": "6.00",
                "tax_category": "S",
                "tax_rate": "15",
            }
        ],
        "sum_of_line_net_amounts": "200.00",
        "allowances_total": "10.00",
        "charges_total": "10.00",
        "tax_exclusive_amount": "200.00",
        "tax_total": "30.00",
        "tax_total_sar": "112.50",
        "tax_total_in_accounting_currency": "112.50",
        "tax_inclusive_amount": "230.00",
        "prepaid_amount": "46.00",
        "rounding_amount": "0.50",
        "amount_due": "184.50",
    }


def _unset(value: Any, seen: dict[tuple[str, str], bool]) -> None:
    """Record, per model field, whether any instance sets it."""
    if isinstance(value, list):
        for item in value:
            _unset(item, seen)
    elif isinstance(value, BaseModel):
        for name in type(value).model_fields:
            key = (type(value).__name__, name)
            seen[key] = seen.get(key, False) or (
                name in value.model_fields_set and getattr(value, name) is not None
            )
            _unset(getattr(value, name), seen)


def _models(model: type[BaseModel], found: set[type[BaseModel]]) -> set[type[BaseModel]]:
    if model in found:
        return found
    found.add(model)
    stack = [f.annotation for f in model.model_fields.values()]
    while stack:
        annotation = stack.pop()
        if isinstance(annotation, type) and issubclass(annotation, BaseModel):
            _models(annotation, found)
        stack.extend(typing.get_args(annotation))
    return found


def test_the_sample_sets_every_field() -> None:
    """A new model field fails here until the sample, and so the round trip, covers it."""
    seen: dict[tuple[str, str], bool] = {}
    _unset(ZatcaInvoice.model_validate(_everything()), seen)
    expected = {(m.__name__, f) for m in _models(ZatcaInvoice, set()) for f in m.model_fields}
    assert expected - {key for key, is_set in seen.items() if is_set} == _REFUSED


def test_no_field_is_dropped() -> None:
    model = ZatcaInvoice.model_validate(_everything())
    again = ZatcaUBLParser().parse(ZatcaUBLSerializer().serialize(model))
    assert again.model_dump() == model.model_dump()


@pytest.mark.skipif(official.find("xsd") is None, reason="ZATCA SDK not configured")
def test_every_field_is_schema_valid(pem: tuple[bytes, bytes]) -> None:
    xml = ZatcaUBLSerializer().serialize(ZatcaInvoice.model_validate(_everything()))
    for document in (xml, stamp.stamp(xml, *pem)[0]):
        result = official.run("xsd", document)
        assert result is not None
        assert result.is_valid, result.errors


def test_stamped_invoice_keeps_ubl_order(pem: tuple[bytes, bytes]) -> None:
    xml = sa__build_invoice(invoice_data(transaction_code="0200000", project_reference="P"))["xml"]
    signed = stamp.stamp(xml, *pem)[0].decode()
    assert signed.index(">QR<") < signed.index("<cac:ProjectReference>")
    assert signed.index("<cac:ProjectReference>") < signed.index("<cac:Signature>")


def _with(path: str, value: Any) -> dict[str, Any]:
    data = invoice_data()
    *parents, name = path.split(".")
    target: Any = data
    for part in parents:
        target = target[int(part)] if part.isdigit() else target[part]
    target[name] = value
    return data


@pytest.mark.parametrize(
    ("path", "value", "field"),
    [
        ("vat_accounting_currency_code", "USD", "vat_accounting_currency_code"),
        ("tax_total_sar", "1.00", "tax_total_sar"),
        ("tax_total_in_accounting_currency", "1.00", "tax_total_in_accounting_currency"),
        ("payment_means.creditor_id", "DE98ZZZ", "payment_means.creditor_id"),
        ("preceding_invoice_date", "2026-01-01", "preceding_invoice_date"),
        ("buyer.electronic_address_scheme", "0088", "buyer.electronic_address_scheme"),
        ("seller.legal_registration_id_scheme", "0088", "legal_registration_id_scheme"),
        ("line_items.0.standard_article_id_scheme", "0160", "standard_article_id_scheme"),
        (
            "allowances_charges",
            [_allowance(True) | {"tax_category": "O", "tax_rate": "5"}],
            "allowances_charges[0].tax_rate",
        ),
        ("issue_time", "10:00:00+05:00", "issue_time"),
        ("issue_time", "10:00:00.5", "issue_time"),
        ("exemptions", {"E": {"code": "VATEX-SA-29"}}, "exemptions.E"),
    ],
)
def test_unwritable_value_is_refused_by_name(path: str, value: Any, field: str) -> None:
    with pytest.raises(ValueError) as error:
        sa__build_invoice(_with(path, value))
    assert field in str(error.value)


def test_payment_terms_are_at_the_ksa_path() -> None:
    xml = sa__build_invoice(invoice_data(payment_terms="30 days"))["xml"]
    assert "<cbc:PaymentNote>30 days</cbc:PaymentNote>" in xml
    assert "<cac:PaymentTerms>" not in xml


def test_legal_registration_id_leaves_the_ksa_identifier_alone() -> None:
    data = invoice_data()
    data["seller"]["legal_registration_id"] = "1234567890"
    xml = sa__build_invoice(data)["xml"]
    assert "<cbc:CompanyID>1234567890</cbc:CompanyID></cac:PartyLegalEntity>" in xml
    assert '<cbc:ID schemeID="CRN">1010101010</cbc:ID></cac:PartyIdentification>' in xml


def _ids(xml: str, party: str) -> list[str]:
    block = xml.split(f"<cac:{party}>")[1].split(f"</cac:{party}>")[0]
    return re.findall(r"<cac:PartyIdentification>(.*?)</cac:PartyIdentification>", block)


def test_identifier_given_twice_is_written_once() -> None:
    data = invoice_data()
    data["seller"]["identifiers"] = [{"id": "1010101010", "scheme_id": "CRN"}] * 2
    xml = sa__build_invoice(data)["xml"]
    assert _ids(xml, "AccountingSupplierParty") == ['<cbc:ID schemeID="CRN">1010101010</cbc:ID>']


def test_identifiers_replace_other_id() -> None:
    data = invoice_data()
    del data["seller"]["other_id"], data["seller"]["other_id_scheme"]
    data["seller"]["identifiers"] = [{"id": "1010101010", "scheme_id": "CRN"}]
    result = sa__build_invoice(data)
    assert failures(result["xml"]) == set()
    assert _ids(result["xml"], "AccountingSupplierParty") == [
        '<cbc:ID schemeID="CRN">1010101010</cbc:ID>'
    ]
    assert sa__build_invoice(sa__parse_invoice(result["xml"]))["xml"] == result["xml"]


def test_parsing_keeps_every_identification() -> None:
    """A received document with two is read whole, and cannot be built again."""
    one = '<cac:PartyIdentification><cbc:ID schemeID="CRN">1010101010</cbc:ID>'
    two = '<cac:PartyIdentification><cbc:ID schemeID="MOM">2</cbc:ID></cac:PartyIdentification>'
    xml = sa__build_invoice(invoice_data())["xml"].replace(one, two + one)
    parsed = sa__parse_invoice(xml)
    assert [i["id"] for i in parsed["seller"]["identifiers"]] == ["2", "1010101010"]
    with pytest.raises(ValueError, match="seller.identifiers"):
        sa__build_invoice(parsed)


@pytest.mark.parametrize(
    ("party", "identifiers", "field"),
    [
        ("seller", [{"id": "2020202020", "scheme_id": "CRN"}], "seller.identifiers"),
        ("seller", [{"id": "1010101010", "scheme_id": "MOM"}], "seller.identifiers"),
        (
            "buyer",
            [{"id": "1", "scheme_id": "CRN"}, {"id": "2", "scheme_id": "NAT"}],
            "buyer.identifiers",
        ),
    ],
)
def test_invalid_identifiers_are_refused(
    party: str, identifiers: list[dict[str, str]], field: str
) -> None:
    data = invoice_data()
    data[party]["identifiers"] = identifiers
    with pytest.raises(ValueError, match=field):
        sa__build_invoice(data)
