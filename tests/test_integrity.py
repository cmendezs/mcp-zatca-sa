"""Hash, chain, QR and stamp."""

from __future__ import annotations

import base64
from pathlib import Path

import pytest
from conftest import invoice_data
from lxml import etree

from mcp_zatca_sa.tools import integrity
from mcp_zatca_sa.tools.invoice import sa__build_invoice, sa__validate_invoice
from mcp_zatca_sa.utils import hashing, stamp
from mcp_zatca_sa.utils.xml import parse


def build(**changes: object) -> str:
    return sa__build_invoice(invoice_data(**changes))["xml"]


def stamped(pem: tuple[bytes, bytes]) -> str:
    return stamp.stamp(build(transaction_code="0200000"), *pem)[0].decode()


def test_initial_previous_hash() -> None:
    assert base64.b64decode(hashing.INITIAL_PREVIOUS_HASH).decode().startswith("5feceb66ffc86f38")


def test_chain() -> None:
    first = build()
    link = integrity.sa__compute_invoice_hash(first)["invoice_hash"]
    second = build(invoice_number="T-2", invoice_counter_value=2, previous_invoice_hash=link)
    assert integrity.sa__verify_invoice_chain([first, second])["valid"]
    assert not integrity.sa__verify_invoice_chain([second, first])["valid"]


def test_stamp_keeps_the_hash_and_verifies(pem: tuple[bytes, bytes]) -> None:
    unsigned = build(transaction_code="0200000")
    signed, digest, payload = stamp.stamp(unsigned, *pem)
    assert digest == hashing.invoice_hash(unsigned) == hashing.invoice_hash(signed)
    assert stamp.verify(signed) == []
    tags = integrity.sa__decode_qr(payload)
    assert sorted(tags, key=int) == [str(n) for n in range(1, 10)]
    assert tags["2"] == "300000000000003"
    assert tags["4"] == "115.00"
    assert tags["6"] == digest


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("Test Buyer", "Other Buyer"),
        ("<xades:SigningTime>2", "<xades:SigningTime>1"),
    ],
)
def test_tampering_is_detected(pem: tuple[bytes, bytes], before: str, after: str) -> None:
    signed = stamped(pem)
    assert before in signed
    assert stamp.verify(signed.replace(before, after, 1))


def test_stamping_twice_is_refused(pem: tuple[bytes, bytes]) -> None:
    with pytest.raises(ValueError, match="already"):
        stamp.stamp(stamped(pem), *pem)


def test_stamp_tool_reads_files_and_never_returns_the_key(
    pem: tuple[bytes, bytes], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    key, certificate = tmp_path / "key.pem", tmp_path / "cert.pem"
    key.write_bytes(pem[0])
    certificate.write_bytes(pem[1])
    monkeypatch.setenv(integrity.KEY_ENV, str(key))
    monkeypatch.setenv(integrity.CERT_ENV, str(certificate))
    result = integrity.sa__stamp_invoice(build(transaction_code="0200000"))
    assert "PRIVATE KEY" not in str(result)
    assert "Experimental" in result["warning"]


def test_stamp_tool_without_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(integrity.KEY_ENV, raising=False)
    with pytest.raises(ValueError, match=integrity.KEY_ENV):
        integrity.sa__stamp_invoice(build(transaction_code="0200000"))


def test_qr_of_unsigned_invoices() -> None:
    assert integrity.sa__generate_qr(build())["png_base64"]
    with pytest.raises(ValueError, match="sa__stamp_invoice"):
        integrity.sa__generate_qr(build(transaction_code="0200000"))


def test_missing_sdk_is_reported_not_passed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ZATCA_SDK_PATH", raising=False)
    report = sa__validate_invoice(build())
    status = {stage["stage"]: stage["status"] for stage in report["stages"]}
    assert status["xsd"] == status["zatca_schematron"] == "unavailable"
    assert not report["compliant_with_implemented_ksa_rules"]
    assert report["status"] == "not_verified"
    assert not report["valid"]


def test_simplified_without_stamp_fails_integrity() -> None:
    report = sa__validate_invoice(build(transaction_code="0200000"))
    assert not report["valid"]


def test_external_entities_are_not_resolved(tmp_path: Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("do-not-read")
    xml = f'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a SYSTEM "{secret.as_uri()}">]><x>&a;</x>'
    with pytest.raises(etree.XMLSyntaxError, match="DOCTYPE"):
        parse(xml)
