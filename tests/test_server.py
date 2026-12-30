"""Server registration and scope."""

from mcp_zatca_sa.server import TOOLS, mcp
from mcp_zatca_sa.tools.scope import sa__get_scope


def test_tools_are_prefixed() -> None:
    names = [t.__name__ for t in TOOLS]
    assert len(names) == len(set(names)) == 9
    assert all(name.startswith("sa__") for name in names)
    assert mcp is not None


def test_scope_states_what_is_missing() -> None:
    scope = sa__get_scope()
    assert "388" in scope.supported_document_types
    assert any("clearance" in note for note in scope.out_of_scope)
