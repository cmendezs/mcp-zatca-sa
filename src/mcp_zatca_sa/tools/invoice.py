"""Build, parse and validate ZATCA invoices."""

from __future__ import annotations

import uuid
from typing import Any

from mcp_einvoicing_core.input_check import find_unknown_fields

from mcp_zatca_sa.models.invoice import ZatcaInvoice
from mcp_zatca_sa.models.totals import complete_totals
from mcp_zatca_sa.standards.ubl import ZatcaUBLParser, ZatcaUBLSerializer
from mcp_zatca_sa.utils import hashing
from mcp_zatca_sa.validators import pipeline

_EXEMPTION_CATEGORIES = ("E", "Z", "O")
_EXEMPTION_FIELDS = ("code", "reason")


def _refuse_unknown_fields(data: dict[str, Any]) -> None:
    """Raise on input that the model would drop without notice."""
    fields = {k: v for k, v in data.items() if k != "exemptions"}
    unknown = [str(f) for f in find_unknown_fields(ZatcaInvoice, fields)]
    for category, values in (data.get("exemptions") or {}).items():
        if category not in _EXEMPTION_CATEGORIES:
            unknown.append(f"exemptions.{category}")
        elif isinstance(values, dict):
            unknown += [f"exemptions.{category}.{k}" for k in values if k not in _EXEMPTION_FIELDS]
    if unknown:
        raise ValueError(f"Unknown fields: {', '.join(unknown)}.")


def sa__build_invoice(invoice: dict[str, Any]) -> dict[str, Any]:
    """Build the unsigned UBL 2.1 XML of a tax or simplified invoice, credit or debit note.

    Args:
        invoice: Fields of ZatcaInvoice. Required: invoice_number, invoice_date,
            issue_time, transaction_code (0100000 standard, 0200000 simplified),
            invoice_counter_value, previous_invoice_hash, seller, line_items.
            invoice_type_code is 388 (invoice), 381 (credit) or 383 (debit).
            VAT rates are caller input, per line (tax_rate) and per document
            allowance or charge. Exemption codes go in ``exemptions``, for example
            {"Z": {"code": "VATEX-SA-32", "reason": "Export of goods"}}.
            Totals left out are computed. document_uuid is generated when absent.
            For the first document of a chain, previous_invoice_hash is the value
            returned by sa__get_scope as initial_previous_invoice_hash.
            Never reuse an invoice_counter_value. A rejected document keeps its
            counter value, and the next document chains to its hash.
            Unknown field names are refused, as are amounts and VAT rates with
            more than two decimals (unit prices and quantities may have more).
            A line charge goes in line_allowances with is_charge true.
            Every accepted field is written to the XML, or refused by name:
            payment_means.creditor_id, for one, has no place in a ZATCA invoice.

    Returns:
        xml, invoice_hash, mode (clearance or reporting), document_uuid and the
        validation report of the unsigned document.
    """
    data = dict(invoice)
    data.pop("mode", None)  # returned by sa__parse_invoice, derived from transaction_code
    _refuse_unknown_fields(data)
    data.setdefault("document_uuid", str(uuid.uuid4()))
    model = ZatcaInvoice.model_validate(complete_totals(data))
    xml = ZatcaUBLSerializer().serialize(model)
    return {
        "xml": xml.decode(),
        "invoice_hash": hashing.invoice_hash(xml),
        "mode": model.mode,
        "document_uuid": model.document_uuid,
        "validation": pipeline.validate(xml),
    }


def sa__parse_invoice(xml: str) -> dict[str, Any]:
    """Read a ZATCA invoice XML into its fields."""
    model = ZatcaUBLParser().parse(xml.encode())
    return model.model_dump(mode="json") | {"mode": model.mode}


def sa__validate_invoice(xml: str, previous_invoice_hash: str | None = None) -> dict[str, Any]:
    """Validate a ZATCA invoice XML, stage by stage.

    The schema and official Schematron stages need a local copy of the ZATCA SDK
    (environment variable ZATCA_SDK_PATH) and are reported as unavailable without it.

    Args:
        xml: The invoice XML.
        previous_invoice_hash: Hash of the preceding document, to check the chain link.
    """
    return pipeline.validate(xml, previous_invoice_hash)
