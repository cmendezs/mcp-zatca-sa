"""Checks that need the ZATCA SDK files.

The SDK is distributed by ZATCA under its own licence and is not part of this
package. Point ``ZATCA_SDK_PATH`` at a local copy to run the UBL 2.1 schema and
the official Schematron stylesheets.
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

from mcp_einvoicing_core.schematron import (
    ValidationResult,
    XSDValidator,
    load_schematron_validator,
)

from mcp_zatca_sa.validators import ksa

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


@lru_cache(maxsize=8)
def _missing_rules(path: Path, modified: int) -> int:
    ids = set(re.findall(r'id="(BR-[A-Z0-9-]+)"', path.read_text(encoding="utf-8")))
    return len((set(ksa.RULES) | set(ksa.NOT_IMPLEMENTED)) - ids)


def missing_rules() -> int:
    """Count the SDK 3.4.9 rule IDs that the configured ZATCA Schematron lacks.

    Releases share one file name, so the content is what tells them apart. A
    count above zero marks the stylesheet as outdated.
    """
    path = find("ksa")
    return 0 if path is None else _missing_rules(path, path.stat().st_mtime_ns)


def run(kind: str, xml: bytes) -> ValidationResult | None:
    """Run one SDK check. ``None`` means the file is not available."""
    path = find(kind)
    if path is None:
        return None
    return _load(kind, path).validate(xml)  # type: ignore[no-any-return]
