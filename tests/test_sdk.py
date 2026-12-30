"""Checks against the ZATCA SDK. Skipped unless ZATCA_SDK_PATH points to a copy."""

from __future__ import annotations

import re

import pytest
from conftest import invoice_data

from mcp_zatca_sa.tools.invoice import sa__build_invoice, sa__validate_invoice
from mcp_zatca_sa.utils import stamp
from mcp_zatca_sa.validators import ksa, official

pytestmark = pytest.mark.skipif(official.find("ksa") is None, reason="ZATCA SDK not configured")


@pytest.mark.parametrize("code", ["0100000", "0200000"])
def test_built_invoice_passes_the_sdk(code: str, pem: tuple[bytes, bytes]) -> None:
    xml = sa__build_invoice(invoice_data(transaction_code=code))["xml"]
    if code.startswith("02"):
        xml = stamp.stamp(xml, *pem)[0].decode()
    report = sa__validate_invoice(xml)
    findings = [f for stage in report["stages"] for f in stage["findings"]]
    assert report["compliant_with_implemented_ksa_rules"], findings
    assert not findings


def test_every_sdk_rule_is_accounted_for() -> None:
    source = official.find("ksa").read_text(encoding="utf-8")  # type: ignore[union-attr]
    ids = set(re.findall(r'id="(BR-[A-Z0-9-]+)"', source))
    assert ids - set(ksa.RULES) - set(ksa.NOT_IMPLEMENTED) == set()
