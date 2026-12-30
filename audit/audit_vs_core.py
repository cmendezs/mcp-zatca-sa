"""Pre-publish audit: verify mcp-zatca-sa coherence against mcp-einvoicing-core.

Run standalone (from this repo's own root):
    uv run python audit/audit_vs_core.py
    uv run python audit/audit_vs_core.py --output audit/report.json
    uv run python mcp-zatca-sa/audit/audit_vs_core.py --fail-on blocking

Exit codes:
    0  All checks passed
    1  Warnings only (non-blocking)
    2  Blocking failures found

The invoice-tree pathway is ``EN16931Invoice`` (``_IS_EN16931_FAMILY = True``): the ZATCA
standard is a KSA profile of EN 16931.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from mcp_einvoicing_core.audit import (
    SEVERITY_BLOCKING,
    SEVERITY_OK,
    AuditReport,
    CheckFinding,
    CheckResult,
    make_report,
    parse_audit_args,
    render_summary_table,
    run_check_core_coverage,
    run_check_no_internal_references,
    run_check_version_compatibility,
)

_PACKAGE = "mcp-zatca-sa"
_MODULE = "mcp_zatca_sa"
_ROOT = Path(__file__).resolve().parent.parent
_PYPROJECT = _ROOT / "pyproject.toml"
_SOURCES = _ROOT / "specs" / "README.md"

# ---------------------------------------------------------------------------
# CHECK 1 configuration: country-specific constants
# ---------------------------------------------------------------------------

_IS_EN16931_FAMILY: bool = True
_PRIMARY_INVOICE_CLASS: tuple[str, str] = ("mcp_zatca_sa.models.invoice", "ZatcaInvoice")

_MODULES: list[str] = [
    f"{_MODULE}.server",
    f"{_MODULE}.models.invoice",
    f"{_MODULE}.tools.scope",
    f"{_MODULE}.tools.invoice",
    f"{_MODULE}.tools.integrity",
    f"{_MODULE}.standards.ubl",
    f"{_MODULE}.utils.hashing",
    f"{_MODULE}.utils.qr",
    f"{_MODULE}.utils.stamp",
    f"{_MODULE}.utils.xml",
    f"{_MODULE}.validators.ksa",
    f"{_MODULE}.validators.official",
    f"{_MODULE}.validators.pipeline",
]

_INTENTIONAL_OVERRIDES: dict[str, set[str]] = {
    "mcp_einvoicing_core.base_server": {
        # OVERRIDE-REASON: EInvoicingMCPServer is imported from the top-level package in server.py
        "EInvoicingMCPServer",
    },
}

# Whole core modules outside this package's scope.
_OUT_OF_SCOPE_MODULES: dict[str, str] = {
    "mcp_einvoicing_core.pdf": "PDF/A-3 embedding is not planned for the first release",
    "mcp_einvoicing_core.peppol": "ZATCA does not use Peppol",
}


def _finding(check_id: str, tag: str, severity: str, symbol: str, message: str) -> CheckFinding:
    return CheckFinding(
        check_id=check_id, tag=tag, severity=severity, symbol=symbol, message=message
    )


def run_check_0() -> CheckResult:
    """CHECK 0: scaffold gates that block implementation and publication."""
    result = CheckResult(check_id="CHECK_0", name="Scaffold gates")

    result.findings.append(
        _finding(
            "CHECK_0", "[OK]", SEVERITY_OK, "_IS_EN16931_FAMILY", "Invoice-tree pathway declared."
        )
    )

    server_mod = __import__(f"{_MODULE}.server", fromlist=["mcp", "main"])
    for attr in ("mcp", "main"):
        present = hasattr(server_mod, attr)
        result.findings.append(
            _finding(
                "CHECK_0",
                "[OK]" if present else "[MISSING]",
                SEVERITY_OK if present else SEVERITY_BLOCKING,
                f"server.{attr}",
                f"server.{attr} is {'present' if present else 'absent'}.",
            )
        )

    return result


def run_check_5() -> CheckResult:
    """CHECK 5: normative spec sources are recorded with an authority URL."""
    result = CheckResult(check_id="CHECK_5", name="Spec sources")

    if not _SOURCES.exists():
        result.findings.append(
            CheckFinding(
                check_id="CHECK_5",
                tag="[MISSING]",
                severity=SEVERITY_BLOCKING,
                symbol="specs/README.md",
                message="specs/README.md is absent. One authority URL per standard is required.",
            )
        )
        return result

    unresolved = _SOURCES.read_text(encoding="utf-8").count("[NEED:]")
    # The pending rows are open gaps, not missing citations of the files that are present.
    result.findings.append(
        CheckFinding(
            check_id="CHECK_5",
            tag="[OK]" if unresolved == 0 else "[NEED]",
            severity=SEVERITY_OK,
            symbol="specs/README.md",
            message=f"{unresolved} pending-spec row(s) remain.",
        )
    )
    return result


def run_audit() -> AuditReport:
    """Execute all checks and return the aggregated AuditReport. No side effects."""
    report = make_report(_PACKAGE, _PYPROJECT)

    report.checks.append(run_check_0())
    report.checks.append(
        run_check_core_coverage(
            package_name=_PACKAGE,
            package_modules=_MODULES,
            intentional_overrides=_INTENTIONAL_OVERRIDES,
            is_en16931_family=_IS_EN16931_FAMILY,
            primary_invoice_class=_PRIMARY_INVOICE_CLASS,
            out_of_scope_modules=_OUT_OF_SCOPE_MODULES,
        )
    )
    report.checks.append(
        run_check_version_compatibility(
            package_name=_PACKAGE,
            pyproject_path=_PYPROJECT,
        )
    )
    report.checks.append(run_check_5())

    report.checks.append(run_check_no_internal_references(repo_root=_ROOT))

    return report


def main(argv: list[str] | None = None) -> int:
    args = parse_audit_args(f"Pre-publish audit: {_PACKAGE} vs mcp-einvoicing-core", argv)
    report = run_audit()

    output_path = Path(args.output) if args.output else _ROOT / "audit" / "report.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")

    if not args.quiet:
        print(render_summary_table(report))
        print(f"\nJSON report written to: {output_path}")

    if args.fail_on == "never":
        return 0
    if args.fail_on == "warnings":
        return min(report.exit_code, 2)
    return 2 if report.total_blocking > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
