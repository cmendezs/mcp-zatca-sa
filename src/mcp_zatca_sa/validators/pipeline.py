"""Staged validation. A stage that cannot run is reported, never counted as passed.

A document is valid only when the UBL schema and both ZATCA stylesheets ran
and passed. Without them the best status is not_verified.
"""

from __future__ import annotations

from typing import Any

from mcp_zatca_sa.utils import hashing, qr, stamp
from mcp_zatca_sa.utils.xml import nodes, parse, text
from mcp_zatca_sa.validators import en16931, ksa, official

PASSED, FAILED, SKIPPED, UNAVAILABLE = "passed", "failed", "skipped", "unavailable"
STALE = "stale"
VALID, INVALID, NOT_VERIFIED = "valid", "invalid", "not_verified"

# Stages whose failure makes a document invalid.
_BLOCKING = ("xsd", "en16931", "en16931_rules", "ksa_rules", "zatca_schematron", "integrity")
# Stages that must have passed before a document is reported valid.
_REQUIRED = ("xsd", "en16931", "zatca_schematron")


def _stage(name: str, status: str, findings: list[dict[str, str]] | None = None) -> dict[str, Any]:
    return {"stage": name, "status": status, "findings": findings or []}


def _finding(rule: str, severity: str, message: str) -> dict[str, str]:
    return {"rule_id": rule, "severity": severity, "message": message}


def _from_result(name: str, result: Any) -> dict[str, Any]:
    if result is None:
        return _stage(name, UNAVAILABLE)
    findings = [_finding(m.rule_id, m.severity, m.text) for m in (*result.errors, *result.warnings)]
    return _stage(name, PASSED if result.is_valid else FAILED, findings)


def _schema(data: bytes) -> dict[str, Any]:
    return _from_result("xsd", official.run("xsd", data))


def _en16931(data: bytes) -> dict[str, Any]:
    """ZATCA's own EN 16931 stylesheet. Core's generic rules do not fit the KSA profile."""
    return _from_result("en16931", official.run("en16931", data))


def _rules(name: str, found: list[tuple[str, str, str]]) -> dict[str, Any]:
    findings = [_finding(*f) for f in found]
    failed = any(f["severity"] == "error" for f in findings)
    return _stage(name, FAILED if failed else PASSED, findings)


def _zatca_schematron(data: bytes) -> dict[str, Any]:
    """The official KSA stylesheet. An outdated one is reported and never blocks."""
    stage = _from_result("zatca_schematron", official.run("ksa", data))
    missing = official.missing_rules()
    if stage["status"] != UNAVAILABLE and missing:
        note = (
            f"The ZATCA Schematron in {official.ENV_VAR} is outdated: it lacks {missing} "
            "rule IDs of SDK 3.4.9. Its findings are informational, "
            "and the invoice cannot be reported valid."
        )
        stage["status"] = STALE
        stage["findings"].insert(0, _finding("stale-rules", "warning", note))
    return stage


def _integrity(data: bytes, previous_hash: str | None) -> dict[str, Any]:
    root = parse(data)
    problems: list[str] = []
    simplified = text(root, "cbc:InvoiceTypeCode/@name").startswith("02")
    stamped = bool(nodes(root, "ext:UBLExtensions//ds:Signature"))
    if stamped:
        problems += stamp.verify(data)
    elif simplified:
        problems.append("A simplified invoice needs a cryptographic stamp.")
    if previous_hash is not None:
        found = text(
            root,
            "cac:AdditionalDocumentReference[cbc:ID='PIH']//cbc:EmbeddedDocumentBinaryObject",
        )
        if found != previous_hash:
            problems.append("The previous invoice hash does not match.")
    if not stamped and qr.embedded(data):
        values = qr.decode(qr.embedded(data))
        problems += qr.mismatches(data, values)
        if values.get(6) != hashing.invoice_hash(data).encode():
            problems.append("QR tag 6 does not match the invoice hash.")
    findings = [_finding("integrity", "error", p) for p in problems]
    if problems:
        return _stage("integrity", FAILED, findings)
    if not stamped and previous_hash is None:
        return _stage("integrity", SKIPPED)
    return _stage("integrity", PASSED)


def validate(xml: str | bytes, previous_hash: str | None = None) -> dict[str, Any]:
    """Run every stage and summarise the outcome."""
    data = xml.encode() if isinstance(xml, str) else xml
    parse(data)  # fail early on unsafe or malformed XML
    stages = [
        _schema(data),
        _en16931(data),
        _rules("en16931_rules", en16931.check(data)),
        _rules("ksa_rules", ksa.check(data)),
        _zatca_schematron(data),
    ]
    try:
        stages.append(_integrity(data, previous_hash))
    except ValueError as exc:
        stages.append(_stage("integrity", FAILED, [_finding("integrity", "error", str(exc))]))

    status = {s["stage"]: s["status"] for s in stages}
    missing = [n for n in _REQUIRED if status[n] != PASSED]
    if any(status[name] == FAILED for name in _BLOCKING):
        outcome, summary = INVALID, "Validation failed."
    elif missing:
        outcome = NOT_VERIFIED
        summary = (
            f"Not verified: no failure found, but these checks did not run: {', '.join(missing)}."
        )
    else:
        outcome, summary = VALID, "Compliant with the implemented KSA rules."
    if status["zatca_schematron"] == STALE:
        summary += " The ZATCA Schematron is outdated and was not counted."
    return {
        "valid": outcome == VALID,
        "status": outcome,
        "compliant_with_implemented_ksa_rules": outcome == VALID,
        "summary": summary,
        "stages": stages,
    }
