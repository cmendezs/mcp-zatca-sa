"""MCP server entry point."""

from typing import Any

from mcp_einvoicing_core import EInvoicingMCPServer

from mcp_zatca_sa.tools import scope

TOOLS = (scope.sa__get_scope,)


def _register_sa_tools(mcp: Any) -> None:
    for tool in TOOLS:
        mcp.tool()(tool)


mcp = EInvoicingMCPServer(
    "mcp-zatca-sa",
    instructions=(
        "Saudi Arabia (ZATCA FATOORA) e-invoicing. This is an early scaffold: it cannot "
        "build, validate, sign or submit invoices yet. Call sa__get_scope before relying "
        "on it."
    ),
)
mcp.register_plugin(_register_sa_tools, "sa")


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
