"""Server registration and scope."""

from mcp_zatca_sa.server import TOOLS, mcp
from mcp_zatca_sa.tools.scope import sa__get_scope


def test_tools_are_prefixed() -> None:
    assert [t.__name__ for t in TOOLS] == ["sa__get_scope"]
    assert mcp is not None


def test_scope_claims_no_document_support() -> None:
    scope = sa__get_scope()
    assert scope.supported_document_types == []
    assert any("clearance" in note for note in scope.out_of_scope)
