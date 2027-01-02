"""Checks against the ZATCA SDK. Skipped unless ZATCA_SDK_PATH points to a copy."""

from __future__ import annotations

import re
from typing import Any

import pytest
from conftest import invoice_data

from mcp_zatca_sa.tools.invoice import sa__build_invoice, sa__validate_invoice
from mcp_zatca_sa.utils import stamp
from mcp_zatca_sa.validators import en16931, ksa, official

pytestmark = pytest.mark.skipif(official.find("ksa") is None, reason="ZATCA SDK not configured")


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
_LINE = {"name": "Goods", "quantity": "1", "unit_code": "PCE", "unit_price": "100.00"}
_CASES: dict[str, dict[str, Any]] = {
    "standard": {},
    "simplified": {"transaction_code": "0200000"},
    "prepayment": {"prepayments": [_PREPAYMENT]},
    "simplified-prepayment": {"transaction_code": "0200000", "prepayments": [_PREPAYMENT]},
    "credit": {"invoice_type_code": "381", **_NOTE},
    "debit": {"invoice_type_code": "383", **_NOTE},
    "foreign-currency": {"currency_code": "USD", "tax_total_sar": "56.25"},
    "zero-rated-export": {
        "transaction_code": "0100100",
        "buyer": {
            "name": "Foreign Buyer",
            "address": {
                "line_one": "Main Street",
                "city": "Paris",
                "postcode": "75001",
                "country_code": "FR",
            },
            "other_id": "AB123",
            "other_id_scheme": "OTH",
        },
        "line_items": [_LINE | {"tax_category": "Z", "tax_rate": "0"}],
        "exemptions": {"Z": {"code": "VATEX-SA-32", "reason": "Export of goods"}},
    },
}


@pytest.mark.parametrize("changes", _CASES.values(), ids=_CASES.keys())
def test_built_invoice_passes_the_sdk(changes: dict[str, Any], pem: tuple[bytes, bytes]) -> None:
    xml = sa__build_invoice(invoice_data(**changes))["xml"]
    if changes.get("transaction_code", "").startswith("02"):
        xml = stamp.stamp(xml, *pem)[0].decode()
    report = sa__validate_invoice(xml)
    findings = [f for stage in report["stages"] for f in stage["findings"]]
    assert report["status"] == "valid", findings
    assert not findings


def test_qr_of_the_official_samples() -> None:
    """Where a sample passes the stamp check apart from tags 1 to 5, those tags match."""
    samples = sorted(official.find("en16931").parents[3].rglob("Samples/**/*.xml"))  # type: ignore[union-attr]
    tags = tuple(f"QR tag {n} " for n in range(1, 6))
    good = [s for s in samples if all(m.startswith(tags) for m in stamp.verify(s.read_bytes()))]
    assert len(good) >= 10
    for sample in good:
        assert stamp.verify(sample.read_bytes()) == [], sample.name


def test_official_samples_and_the_package_rules() -> None:
    """The package's EN 16931 rules find no more than ZATCA's stylesheet does."""
    samples = sorted(official.find("en16931").parents[3].rglob("Samples/**/*.xml"))  # type: ignore[union-attr]
    assert len(samples) >= 20
    for sample in samples:
        data = sample.read_bytes()
        theirs = official.run("en16931", data)
        assert theirs is not None
        ids = {m.rule_id for m in (*theirs.errors, *theirs.warnings)}
        ours = {rule for rule, _, _ in en16931.check(data)}
        assert ours <= ids, sample.name


def test_every_sdk_rule_is_accounted_for() -> None:
    source = official.find("ksa").read_text(encoding="utf-8")  # type: ignore[union-attr]
    ids = set(re.findall(r'id="(BR-[A-Z0-9-]+)"', source))
    assert ids - set(ksa.RULES) - set(ksa.NOT_IMPLEMENTED) == set()
