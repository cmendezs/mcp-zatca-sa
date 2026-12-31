"""Staged validation. A stage that cannot run is reported, never counted as passed."""

from __future__ import annotations

from typing import Any

from mcp_einvoicing_core.schematron_artifacts import en16931_base_schematron_validator

from mcp_zatca_sa.utils import hashing, qr, stamp
from mcp_zatca_sa.utils.xml import nodes, parse, text
from mcp_zatca_sa.validators import ksa, official

PASSED, FAILED, SKIPPED, UNAVAILABLE = "passed", "failed", "skipped", "unavailable"
STALE = "stale"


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
    result = official.run("en16931", data)
    if result is None:
        try:
            result = en16931_base_schematron_validator().validate(data)
        except ImportError:
            return _stage("en16931", UNAVAILABLE)
    return _from_result("en16931", result)


def _zatca_schematron(data: bytes) -> dict[str, Any]:
    """The official KSA stylesheet. An outdated one is reported and never blocks."""
    stage = _from_result("zatca_schematron", official.run("ksa", data))
    missing = official.missing_rules()
    if stage["status"] != UNAVAILABLE and missing:
        note = (
            f"The ZATCA Schematron in {official.ENV_VAR} is outdated: it lacks {missing} "
            "rule IDs of SDK 3.4.9. Its findings are informational."
        )
        stage["status"] = STALE
        stage["findings"].insert(0, _finding("stale-rules", "warning", note))
    return stage


def _ksa(data: bytes) -> dict[str, Any]:
    findings = [_finding(*f) for f in ksa.check(data)]
    failed = any(f["severity"] == "error" for f in findings)
    return _stage("ksa_rules", FAILED if failed else PASSED, findings)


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
        payload = qr.decode(qr.embedded(data))
        if payload.get(6) != hashing.invoice_hash(data).encode():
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
    stages = [_schema(data), _en16931(data), _ksa(data)]
    stages.append(_zatca_schematron(data))
    try:
        stages.append(_integrity(data, previous_hash))
    except ValueError as exc:
        stages.append(_stage("integrity", FAILED, [_finding("integrity", "error", str(exc))]))

    status = {s["stage"]: s["status"] for s in stages}
    blocking = ("xsd", "ksa_rules", "zatca_schematron", "integrity")
    valid = not any(status[name] == FAILED for name in blocking)
    checked = status["xsd"] == PASSED and status["ksa_rules"] == PASSED
    compliant = valid and checked and status["integrity"] in (PASSED, SKIPPED)
    if compliant:
        summary = "Compliant with the implemented KSA rules."
    elif valid:
        missing = ", ".join(n for n in blocking if status[n] == UNAVAILABLE)
        summary = f"No failure found, but these checks did not run: {missing or 'none'}."
    else:
        summary = "Validation failed."
    if status["zatca_schematron"] == STALE:
        summary += " The ZATCA Schematron is outdated and was not counted."
    return {
        "valid": valid,
        "compliant_with_implemented_ksa_rules": compliant,
        "summary": summary,
        "stages": stages,
    }
