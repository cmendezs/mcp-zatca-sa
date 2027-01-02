"""MCP server entry point."""

from typing import Any

from mcp_einvoicing_core import EInvoicingMCPServer

from mcp_zatca_sa.tools import integrity, invoice, scope

TOOLS = (
    invoice.sa__build_invoice,
    invoice.sa__validate_invoice,
    invoice.sa__parse_invoice,
    integrity.sa__compute_invoice_hash,
    integrity.sa__verify_invoice_chain,
    integrity.sa__generate_qr,
    integrity.sa__decode_qr,
    integrity.sa__stamp_invoice,
    scope.sa__get_scope,
)


def _register_sa_tools(mcp: Any) -> None:
    for tool in TOOLS:
        mcp.tool()(tool)


mcp = EInvoicingMCPServer(
    "mcp-zatca-sa",
    instructions=(
        "Saudi Arabia (ZATCA FATOORA) e-invoicing: build, validate, hash, stamp and QR "
        "encode invoices offline. It does not submit anything to ZATCA. VAT rates are "
        "caller input. A result is valid only when the ZATCA SDK checks ran; otherwise "
        "its status is not_verified. Call sa__get_scope before relying on a result."
    ),
)
mcp.register_plugin(_register_sa_tools, "sa")


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
