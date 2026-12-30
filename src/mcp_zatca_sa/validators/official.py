"""Checks that need the ZATCA SDK files.

The SDK is distributed by ZATCA under its own licence and is not part of this
package. Point ``ZATCA_SDK_PATH`` at a local copy to run the UBL 2.1 schema and
the official Schematron stylesheets.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from mcp_einvoicing_core.schematron import (
    ValidationResult,
    XSDValidator,
    load_schematron_validator,
)

ENV_VAR = "ZATCA_SDK_PATH"
_PATTERNS = {
    "xsd": "UBL-Invoice-2.1.xsd",
    "ksa": "*ZATCA_E-invoice_Validation_Rules.xsl",
    "en16931": "CEN-EN16931-UBL.xsl",
}


def find(kind: str) -> Path | None:
    """Locate one SDK file, or ``None`` when the SDK is not configured."""
    root = os.environ.get(ENV_VAR)
    if not root:
        return None
    return next(iter(sorted(Path(root).rglob(_PATTERNS[kind]))), None)


@lru_cache(maxsize=8)
def _load(kind: str, path: Path):  # type: ignore[no-untyped-def]
    return XSDValidator(path) if kind == "xsd" else load_schematron_validator(path)


def run(kind: str, xml: bytes) -> ValidationResult | None:
    """Run one SDK check. ``None`` means the file is not available."""
    path = find(kind)
    if path is None:
        return None
    return _load(kind, path).validate(xml)  # type: ignore[no-any-return]
