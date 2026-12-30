"""Scope introspection."""

from mcp_einvoicing_core import BaseScopeInfo


def sa__get_scope() -> BaseScopeInfo:
    """Report what this server supports today and what it leaves out."""
    return BaseScopeInfo(
        schema_version="1.2",
        phase=0,
        supported_document_types=[],
        out_of_scope=[
            "Building, parsing and validating invoices: not implemented yet",
            "Invoice hash, QR code and cryptographic stamp: not implemented yet",
            "Onboarding (CSR, CSID), clearance and reporting: not supported",
        ],
    )
