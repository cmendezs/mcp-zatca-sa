"""EN 16931 mandatory field, total and VAT category rules (XML standard 1.2, section 13.2).

They run without the ZATCA SDK and cover a part of ZATCA's EN 16931 stylesheet
only: code lists, field lengths other than the line identifier and most decimal
rules are not here. Rule identifiers and severities follow the stylesheet of the
ZATCA SDK 3.4.9, so several total rules are warnings. ``SA-AMOUNT-FORMAT`` is a
check of this package: an amount, rate or quantity that is not a decimal number.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from decimal import ROUND_HALF_UP, Decimal

from lxml import etree

from mcp_zatca_sa.utils.xml import nodes, parse, text

Finding = tuple[str, str, str]

_ERROR, _WARNING = "error", "warning"
_DECIMAL = re.compile(r"\s*[+-]?(\d+(\.\d*)?|\.\d+)\s*")
_NUMERIC = "|".join(
    f"//cbc:{name}"
    for name in (
        "Amount",
        "BaseAmount",
        "PriceAmount",
        "TaxAmount",
        "TaxableAmount",
        "LineExtensionAmount",
        "TaxExclusiveAmount",
        "TaxInclusiveAmount",
        "AllowanceTotalAmount",
        "ChargeTotalAmount",
        "PrepaidAmount",
        "PayableRoundingAmount",
        "PayableAmount",
        "RoundingAmount",
        "Percent",
        "InvoicedQuantity",
        "BaseQuantity",
    )
)

# Rules that fail when the amounts of a document do not add up.
TOTAL_RULES: frozenset[str] = frozenset(
    {f"BR-CO-{n}" for n in range(10, 18)}
    | {f"BR-{category}-0{n}" for category in "SZEO" for n in (8, 9)}
)

_LINE = "cac:InvoiceLine"
_ALLOWANCE = "cac:AllowanceCharge"
_BREAKDOWN = "cac:TaxTotal/cac:TaxSubtotal"
_LINE_CATEGORY = "cac:Item/cac:ClassifiedTaxCategory"

# (rule, severity, context, path that must have a value, message)
_REQUIRED: tuple[tuple[str, str, str, str, str], ...] = (
    ("BR-02", _WARNING, ".", "cbc:ID", "The invoice needs a number."),
    ("BR-03", _ERROR, ".", "cbc:IssueDate", "The invoice needs an issue date."),
    ("BR-04", _ERROR, ".", "cbc:InvoiceTypeCode", "The invoice needs a type code."),
    ("BR-05", _ERROR, ".", "cbc:DocumentCurrencyCode", "The invoice needs a currency code."),
    ("BR-06", _WARNING, ".",
     "cac:AccountingSupplierParty/cac:Party/cac:PartyLegalEntity/cbc:RegistrationName",
     "The seller needs a name."),
    ("BR-09", _WARNING, "cac:AccountingSupplierParty/cac:Party/cac:PostalAddress",
     "cac:Country/cbc:IdentificationCode", "The seller address needs a country code."),
    ("BR-25", _WARNING, _LINE, "cac:Item/cbc:Name", "A line needs an item name."),
    ("BR-21", _WARNING, _LINE, "cbc:ID", "A line needs an identifier."),
    ("BR-CO-04", _ERROR, _LINE, _LINE_CATEGORY + "/cbc:ID", "A line needs a VAT category."),
    ("BR-55", _ERROR, "cac:BillingReference", "cac:InvoiceDocumentReference/cbc:ID",
     "A billing reference needs an invoice number."),
)  # fmt: skip

# The same, where an empty element is enough.
_PRESENT: tuple[tuple[str, str, str, str, str], ...] = (
    ("BR-08", _WARNING, ".", "cac:AccountingSupplierParty/cac:Party/cac:PostalAddress",
     "The seller needs a postal address."),
    ("BR-13", _WARNING, "cac:LegalMonetaryTotal", "cbc:TaxExclusiveAmount",
     "The total without VAT is required."),
    ("BR-14", _ERROR, "cac:LegalMonetaryTotal", "cbc:TaxInclusiveAmount",
     "The total with VAT is required."),
    ("BR-15", _ERROR, "cac:LegalMonetaryTotal", "cbc:PayableAmount",
     "The amount due is required."),
    ("BR-16", _ERROR, ".", _LINE, "The invoice needs at least one line."),
    ("BR-24", _ERROR, _LINE, "cbc:LineExtensionAmount", "A line needs a net amount."),
    ("BR-26", _ERROR, _LINE, "cac:Price/cbc:PriceAmount", "A line needs a net price."),
    ("BR-31", _ERROR, _ALLOWANCE + "[cbc:ChargeIndicator='false']", "cbc:Amount",
     "A document allowance needs an amount."),
    ("BR-32", _ERROR, _ALLOWANCE + "[cbc:ChargeIndicator='false']", "cac:TaxCategory/cbc:ID",
     "A document allowance needs a VAT category."),
    ("BR-41", _ERROR, _LINE + "/cac:AllowanceCharge[cbc:ChargeIndicator='false']", "cbc:Amount",
     "A line allowance needs an amount."),
    ("BR-45", _ERROR, _BREAKDOWN, "cbc:TaxableAmount", "A VAT breakdown needs a taxable amount."),
    ("BR-46", _ERROR, _BREAKDOWN, "cbc:TaxAmount", "A VAT breakdown needs a VAT amount."),
    ("BR-47", _ERROR, _BREAKDOWN, "cac:TaxCategory/cbc:ID", "A VAT breakdown needs a category."),
    ("BR-48", _ERROR, _BREAKDOWN, "cac:TaxCategory/cbc:Percent|cac:TaxCategory[cbc:ID='O']",
     "A VAT breakdown needs a rate."),
    ("BR-CO-18", _ERROR, ".", _BREAKDOWN, "The invoice needs a VAT breakdown."),
)  # fmt: skip


def _amount(element: etree._Element, path: str) -> Decimal | None:
    value = text(element, path)
    return Decimal(value) if _DECIMAL.fullmatch(value) else None


def _sum(element: etree._Element, path: str) -> Decimal:
    """Sum of the values at *path*. A value that is not a number is reported apart."""
    values = ((e.text or "").strip() for e in nodes(element, path))
    return sum((Decimal(v) for v in values if _DECIMAL.fullmatch(v)), Decimal())


def _round2(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def check(xml: str | bytes) -> list[Finding]:
    """Return ``(rule_id, severity, message)`` for each broken rule."""
    return list(dict.fromkeys(_check(parse(xml))))


def _check(root: etree._Element) -> Iterator[Finding]:
    for element in nodes(root, _NUMERIC):
        if not _DECIMAL.fullmatch(element.text or ""):
            name = etree.QName(element).localname
            yield "SA-AMOUNT-FORMAT", _ERROR, f"{name} is not a decimal number: {element.text!r}."
    yield from _fields(root)
    yield from _totals(root)
    yield from _categories(root)


def _fields(root: etree._Element) -> Iterator[Finding]:
    for rule, severity, context, path, message in _REQUIRED:
        if any(not text(element, path) for element in nodes(root, context)):
            yield rule, severity, message
    for rule, severity, context, path, message in _PRESENT:
        if any(not nodes(element, path) for element in nodes(root, context)):
            yield rule, severity, message
    for line in nodes(root, _LINE):
        quantity = nodes(line, "cbc:InvoicedQuantity")
        # The SDK stylesheet also refuses the text "0".
        if not quantity or quantity[0].text == "0":
            yield "BR-22", _ERROR, "A line needs an invoiced quantity."
        if not 1 <= len(text(line, "cbc:ID")) <= 6:
            yield "BR-KSA-F-06-C17", _ERROR, "A line identifier has 1 to 6 characters."


def _totals(root: etree._Element) -> Iterator[Finding]:
    for totals in nodes(root, "cac:LegalMonetaryTotal"):
        lines = _amount(totals, "cbc:LineExtensionAmount")
        exclusive = _amount(totals, "cbc:TaxExclusiveAmount")
        inclusive = _amount(totals, "cbc:TaxInclusiveAmount")
        payable = _amount(totals, "cbc:PayableAmount")
        if lines != _round2(_sum(root, _LINE + "/cbc:LineExtensionAmount")):
            yield "BR-CO-10", _WARNING, "The sum of line amounts differs from the lines."
        adjustments: dict[str, Decimal] = {}
        for rule, indicator, name, label in (
            ("BR-CO-11", "false", "cbc:AllowanceTotalAmount", "allowances"),
            ("BR-CO-12", "true", "cbc:ChargeTotalAmount", "charges"),
        ):
            found = f"{_ALLOWANCE}[cbc:ChargeIndicator='{indicator}']"
            expected = _round2(_sum(root, found + "/cbc:Amount"))
            given = _amount(totals, name) if nodes(totals, name) else None
            adjustments[indicator] = expected if given is None else given
            if given != expected and (nodes(totals, name) or nodes(root, found)):
                yield rule, _ERROR, f"The total of {label} differs from the document {label}."
        net = (lines or Decimal()) + adjustments["true"] - adjustments["false"]
        if exclusive is not None and exclusive != _round2(net):
            yield "BR-CO-13", _WARNING, "The total without VAT does not add up."
        vat = _sum(root, _BREAKDOWN + "/cbc:TaxAmount")
        in_currency = [
            e
            for e in nodes(root, "cac:TaxTotal/cbc:TaxAmount")
            if e.get("currencyID") == text(root, "cbc:DocumentCurrencyCode")
        ]
        if inclusive is not None and (
            not in_currency or exclusive is None or inclusive != _round2(exclusive + vat)
        ):
            yield "BR-CO-15", _ERROR, "The total with VAT differs from the net total plus VAT."
        prepaid = _amount(totals, "cbc:PrepaidAmount") or Decimal()
        rounding = _amount(totals, "cbc:PayableRoundingAmount") or Decimal()
        if payable is not None and (
            inclusive is None or payable != _round2(inclusive - prepaid + rounding)
        ):
            yield "BR-CO-16", _WARNING, "The amount due does not add up."

    for total in nodes(root, "cac:TaxTotal[cac:TaxSubtotal]"):
        subtotals = _round2(_sum(total, "cac:TaxSubtotal/cbc:TaxAmount"))
        if _amount(total, "cbc:TaxAmount") != subtotals:
            yield "BR-CO-14", _ERROR, "The VAT total differs from the VAT breakdown."
    for subtotal in nodes(root, _BREAKDOWN):
        if not _vat_fits(subtotal):
            yield "BR-CO-17", _WARNING, "A category VAT amount is not taxable amount x rate."


def _vat_fits(subtotal: etree._Element) -> bool:
    """Whether the VAT amount is within 1 of taxable amount x rate."""
    rate = _amount(subtotal, "cac:TaxCategory/cbc:Percent")
    taxable = _amount(subtotal, "cbc:TaxableAmount")
    tax = _amount(subtotal, "cbc:TaxAmount")
    if rate is None or taxable is None or tax is None:
        return True  # reported by BR-45 to BR-48 or SA-AMOUNT-FORMAT
    return abs(abs(tax) - _round2(abs(taxable) * rate / 100)) < 1


def _categories(root: etree._Element) -> Iterator[Finding]:
    sources = (
        (5, _LINE, _LINE_CATEGORY, "cbc:LineExtensionAmount", 1),
        (6, _ALLOWANCE + "[cbc:ChargeIndicator='false']", "cac:TaxCategory", "cbc:Amount", -1),
        (7, _ALLOWANCE + "[cbc:ChargeIndicator='true']", "cac:TaxCategory", "cbc:Amount", 1),
    )
    items = [
        (number, nodes(element, path), _amount(element, amount), sign)
        for number, context, path, amount, sign in sources
        for element in nodes(root, context)
    ]
    for category in ("S", "Z", "E", "O"):
        matching = [
            (number, found[0], amount, sign)
            for number, found, amount, sign in items
            if found and text(found[0], "cbc:ID") == category
        ]
        breakdown = [
            s for s in nodes(root, _BREAKDOWN) if text(s, "cac:TaxCategory/cbc:ID") == category
        ]
        if not (matching or breakdown):
            continue
        count = len(breakdown)
        # S and Z may have one breakdown per rate or code, E and O have one.
        if not (count == 1 if category in "EO" else count >= 1):
            yield f"BR-{category}-01", _WARNING, f"Category {category} needs a VAT breakdown."

        if category != "O":
            for number, element, _, _ in matching:
                rate = _amount(element, "cbc:Percent")
                if rate is None or not (rate > 0 if category == "S" else rate == 0):
                    severity = _WARNING if category == "S" and number != 6 else _ERROR
                    wanted = "above zero" if category == "S" else "zero"
                    yield (
                        f"BR-{category}-0{number}",
                        severity,
                        f"The VAT rate of category {category} must be {wanted}.",
                    )

        for subtotal in breakdown:
            rate = _amount(subtotal, "cac:TaxCategory/cbc:Percent")
            expected = sum(
                (
                    sign * amount
                    for _, element, amount, sign in matching
                    if amount is not None
                    and (category != "S" or _amount(element, "cbc:Percent") == rate)
                ),
                Decimal(),
            )
            if _amount(subtotal, "cbc:TaxableAmount") != expected:
                yield (
                    f"BR-{category}-08",
                    _WARNING,
                    f"The taxable amount of category {category} differs from its lines.",
                )
            if category == "S":
                if not _vat_fits(subtotal):
                    yield "BR-S-09", _WARNING, "The VAT of category S is not amount x rate."
            elif _amount(subtotal, "cbc:TaxAmount") != 0:
                yield f"BR-{category}-09", _ERROR, f"The VAT of category {category} must be zero."
