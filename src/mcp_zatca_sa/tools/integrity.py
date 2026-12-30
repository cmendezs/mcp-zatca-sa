"""Invoice hash, hash chain, QR code and cryptographic stamp."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from mcp_einvoicing_core import generate_qr_png_base64

from mcp_zatca_sa.utils import hashing, qr, stamp
from mcp_zatca_sa.utils.xml import parse, text

KEY_ENV = "ZATCA_PRIVATE_KEY_PATH"
CERT_ENV = "ZATCA_CERTIFICATE_PATH"
PASSWORD_ENV = "ZATCA_PRIVATE_KEY_PASSWORD"
_TEXT_TAGS = range(1, 8)


def sa__compute_invoice_hash(xml: str) -> dict[str, str]:
    """Compute the invoice hash, the previous invoice hash of the next document."""
    return {"invoice_hash": hashing.invoice_hash(xml)}


def sa__verify_invoice_chain(
    invoices: list[str], first_previous_invoice_hash: str | None = None
) -> dict[str, Any]:
    """Check the hash chain and counter of invoices given in issuing order.

    Args:
        invoices: Invoice XML documents, oldest first.
        first_previous_invoice_hash: Expected previous hash of the first document.
    """
    problems = hashing.verify_chain(invoices, first_previous_invoice_hash)
    return {"valid": not problems, "problems": problems, "checked": len(invoices)}


def sa__generate_qr(xml: str) -> dict[str, str]:
    """Return the QR payload and its PNG image.

    A stamped invoice returns the QR it carries. An unsigned standard invoice
    returns tags 1 to 6. A simplified invoice needs sa__stamp_invoice first.
    """
    payload = qr.embedded(xml)
    if not payload:
        if text(parse(xml), "cbc:InvoiceTypeCode/@name").startswith("02"):
            raise ValueError("A simplified invoice gets its QR code from sa__stamp_invoice.")
        payload = qr.encode(qr.invoice_values(xml))
    return {"payload": payload, "png_base64": generate_qr_png_base64(payload)}


def sa__decode_qr(payload: str) -> dict[str, str]:
    """Decode a QR payload. Tags 1 to 7 are text, tags 8 and 9 are returned as hex."""
    return {
        str(tag): value.decode("utf-8", "replace") if tag in _TEXT_TAGS else value.hex()
        for tag, value in qr.decode(payload).items()
    }


def sa__stamp_invoice(xml: str) -> dict[str, Any]:
    """Add the cryptographic stamp and QR code to an unsigned invoice. Experimental.

    The key and certificate are read from the PEM files named by
    ZATCA_PRIVATE_KEY_PATH and ZATCA_CERTIFICATE_PATH (optional
    ZATCA_PRIVATE_KEY_PASSWORD). They are never taken as tool input or returned.
    Standard invoices are stamped by ZATCA at clearance, so stamping is needed for
    simplified invoices.
    """
    paths = [os.environ.get(name) for name in (KEY_ENV, CERT_ENV)]
    if not all(paths):
        raise ValueError(f"Set {KEY_ENV} and {CERT_ENV} to PEM files.")
    key_pem, cert_pem = (Path(p).read_bytes() for p in paths if p)
    password = os.environ.get(PASSWORD_ENV)
    signed, digest, payload = stamp.stamp(
        xml, key_pem, cert_pem, password.encode() if password else None
    )
    return {
        "xml": signed.decode(),
        "invoice_hash": digest,
        "qr_payload": payload,
        "warning": (
            "Experimental: not yet verified against the ZATCA compliance checks. "
            "Test in the ZATCA sandbox before use."
        ),
    }
