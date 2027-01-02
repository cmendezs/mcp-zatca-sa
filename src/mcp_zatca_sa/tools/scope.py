"""Scope introspection."""

from mcp_einvoicing_core import BaseScopeInfo

from mcp_zatca_sa.utils.hashing import INITIAL_PREVIOUS_HASH
from mcp_zatca_sa.validators.ksa import RULES
from mcp_zatca_sa.validators.official import ENV_VAR


class ZatcaScopeInfo(BaseScopeInfo):
    """Scope report with the values a caller needs."""

    implemented_ksa_rules: int
    initial_previous_invoice_hash: str
    sdk_path_variable: str


def sa__get_scope() -> ZatcaScopeInfo:
    """Report what this server supports today and what it leaves out."""
    return ZatcaScopeInfo(
        schema_version="1.2",
        phase=1,
        supported_document_types=["388", "381", "383", "386"],
        out_of_scope=[
            "Onboarding (CSR, CSID), clearance and reporting calls: not supported",
            "PDF/A-3 with embedded XML: not supported",
            "Field length rules and some code list rules: run with the ZATCA SDK files",
            "A valid result: needs the ZATCA SDK files, otherwise the status is not_verified",
            "Certificate validation against the ZATCA certificate authority: not done",
        ],
        implemented_ksa_rules=len(RULES),
        initial_previous_invoice_hash=INITIAL_PREVIOUS_HASH,
        sdk_path_variable=ENV_VAR,
    )
