"""Invoice hash and hash chain.

Recipe (Security Features Implementation Standards, checked against the signed
samples of the ZATCA SDK 3.4.9): remove ``ext:UBLExtensions``, ``cac:Signature``
and the QR document reference, canonicalise with C14N 1.1, SHA-256, Base64.
"""

from __future__ import annotations

import base64
import copy
import hashlib

from mcp_einvoicing_core import canonicalize_c14n11

from mcp_zatca_sa.utils.xml import drop, nodes, parse, text

_UNSIGNED_PARTS = "ext:UBLExtensions|cac:Signature|cac:AdditionalDocumentReference[cbc:ID='QR']"

# PIH of the first document of a chain: Base64 of the hex SHA-256 of "0".
INITIAL_PREVIOUS_HASH = base64.b64encode(hashlib.sha256(b"0").hexdigest().encode()).decode()


def invoice_digest(xml: str | bytes) -> bytes:
    """Raw 32-byte invoice hash."""
    root = copy.deepcopy(parse(xml))
    for element in nodes(root, _UNSIGNED_PARTS):
        drop(element)
    return hashlib.sha256(canonicalize_c14n11(root)).digest()


def invoice_hash(xml: str | bytes) -> str:
    """Base64 invoice hash, the value of the next document's PIH."""
    return base64.b64encode(invoice_digest(xml)).decode()


def verify_chain(documents: list[str], first_previous_hash: str | None = None) -> list[str]:
    """Check PIH and counter across *documents*, given in issuing order.

    Returns a list of problems, empty when the chain holds.
    """
    problems: list[str] = []
    expected = first_previous_hash
    last_counter: int | None = None
    for position, xml in enumerate(documents, 1):
        root = parse(xml)
        previous = text(
            root,
            "cac:AdditionalDocumentReference[cbc:ID='PIH']//cbc:EmbeddedDocumentBinaryObject",
        )
        counter = text(root, "cac:AdditionalDocumentReference[cbc:ID='ICV']/cbc:UUID")
        if expected is not None and previous != expected:
            problems.append(f"document {position}: previous invoice hash does not match")
        if not (counter.isascii() and counter.isdigit()):
            problems.append(f"document {position}: invoice counter is missing or not a number")
        else:
            if last_counter is not None and int(counter) <= last_counter:
                problems.append(f"document {position}: invoice counter does not increase")
            last_counter = int(counter)
        expected = invoice_hash(xml)
    return problems
