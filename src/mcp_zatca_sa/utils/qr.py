"""QR code payload: tag, length, value, then Base64 (Security standard, chapter 4)."""

from __future__ import annotations

import base64
from decimal import Decimal, InvalidOperation

from mcp_zatca_sa.utils.hashing import invoice_hash
from mcp_zatca_sa.utils.xml import parse, text

_MAX_LENGTH = 1000
_QR_PATH = "cac:AdditionalDocumentReference[cbc:ID='QR']//cbc:EmbeddedDocumentBinaryObject"


def encode(values: dict[int, bytes]) -> str:
    """Encode tag/value pairs, in tag order."""
    out = bytearray()
    for tag in sorted(values):
        value = values[tag]
        if len(value) > 255:
            raise ValueError(f"QR tag {tag} is longer than 255 bytes.")
        out += bytes((tag, len(value))) + value
    payload = base64.b64encode(bytes(out)).decode()
    if len(payload) > _MAX_LENGTH:
        raise ValueError(f"QR payload is longer than {_MAX_LENGTH} characters.")
    return payload


def decode(payload: str) -> dict[int, bytes]:
    """Decode a QR payload into tag/value pairs."""
    raw = base64.b64decode(payload, validate=True)
    values: dict[int, bytes] = {}
    index = 0
    while index < len(raw):
        if index + 2 > len(raw) or index + 2 + raw[index + 1] > len(raw):
            raise ValueError("Truncated QR payload.")
        tag, length = raw[index], raw[index + 1]
        values[tag] = raw[index + 2 : index + 2 + length]
        index += 2 + length
    return values


def invoice_values(xml: str | bytes) -> dict[int, bytes]:
    """Tags 1 to 6, read from the invoice.

    Tag 4 is the amount due (BT-115). The Security standard calls it "Invoice
    total (with VAT)", but the QR check of the ZATCA SDK 3.4.9 and its signed
    samples use the amount due where the two differ (prepayment, rounding).
    """
    root = parse(xml)
    seller = "cac:AccountingSupplierParty/cac:Party/"
    values = {
        1: text(root, seller + "cac:PartyLegalEntity/cbc:RegistrationName"),
        2: text(root, seller + "cac:PartyTaxScheme/cbc:CompanyID"),
        3: f"{text(root, 'cbc:IssueDate')}T{text(root, 'cbc:IssueTime')}",
        4: text(root, "cac:LegalMonetaryTotal/cbc:PayableAmount"),
        5: text(root, "cac:TaxTotal[cac:TaxSubtotal]/cbc:TaxAmount"),
        6: invoice_hash(xml),
    }
    return {tag: value.encode() for tag, value in values.items()}


def _same(tag: int, carried: bytes, expected: bytes) -> bool:
    """Compare one tag: times with or without Z, amounts as numbers."""
    if tag == 3:
        return carried.removesuffix(b"Z") == expected.removesuffix(b"Z")
    if tag in (4, 5):
        try:
            return Decimal(carried.decode()) == Decimal(expected.decode())
        except (InvalidOperation, UnicodeDecodeError):
            return False
    return carried == expected


def mismatches(xml: str | bytes, values: dict[int, bytes]) -> list[str]:
    """Problems in tags 1 to 5 of a decoded QR code, compared with the invoice."""
    expected = invoice_values(xml)
    problems: list[str] = []
    for tag in range(1, 6):
        if tag not in values:
            problems.append(f"QR tag {tag} is missing.")
        elif not _same(tag, values[tag], expected[tag]):
            problems.append(f"QR tag {tag} does not match the invoice.")
    return problems


def embedded(xml: str | bytes) -> str:
    """QR payload carried by the invoice, or an empty string."""
    return text(parse(xml), _QR_PATH)
