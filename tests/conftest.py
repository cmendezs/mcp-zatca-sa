"""Synthetic invoices and a throwaway signing key, generated for each test run."""

from __future__ import annotations

import datetime as dt
from typing import Any

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from mcp_zatca_sa.utils.hashing import INITIAL_PREVIOUS_HASH


def invoice_data(**changes: Any) -> dict[str, Any]:
    """A standard tax invoice between two invented parties, issued an hour ago."""
    issued = dt.datetime.now(dt.UTC) - dt.timedelta(hours=1)
    address = {
        "line_one": "Test Street",
        "building_number": "1234",
        "district": "Test District",
        "city": "Riyadh",
        "postcode": "12345",
        "country_code": "SA",
    }
    data: dict[str, Any] = {
        "invoice_number": "T-1",
        "invoice_date": issued.date().isoformat(),
        "issue_time": issued.strftime("%H:%M:%S"),
        "transaction_code": "0100000",
        "invoice_counter_value": 1,
        "previous_invoice_hash": INITIAL_PREVIOUS_HASH,
        "document_uuid": "00000000-0000-0000-0000-000000000001",
        "delivery_date": issued.date().isoformat(),
        "payment_means": {"type_code": "10"},
        "seller": {
            "name": "Test Seller",
            "vat_id": "300000000000003",
            "other_id": "1010101010",
            "other_id_scheme": "CRN",
            "address": address,
        },
        "buyer": {"name": "Test Buyer", "vat_id": "311111111100003", "address": address},
        "line_items": [
            {
                "name": "Item",
                "quantity": "2",
                "unit_code": "PCE",
                "unit_price": "50.00",
                "tax_category": "S",
                "tax_rate": "15",
            }
        ],
    }
    return data | changes


@pytest.fixture(scope="session")
def pem() -> tuple[bytes, bytes]:
    """PEM key and self-signed certificate on secp256k1."""
    key = ec.generate_private_key(ec.SECP256K1())
    name = x509.Name(
        [
            x509.NameAttribute(NameOID.DOMAIN_COMPONENT, "local"),
            x509.NameAttribute(NameOID.COMMON_NAME, "Test CA"),
        ]
    )
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(dt.datetime(2026, 1, 1))
        .not_valid_after(dt.datetime(2036, 1, 1))
        .sign(key, hashes.SHA256())
    )
    return (
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ),
        certificate.public_bytes(serialization.Encoding.PEM),
    )
