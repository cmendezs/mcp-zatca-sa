"""KSA business rules, written from the XML Implementation Standard 1.2.

Rule identifiers and severities follow the ZATCA SDK 3.4.9. ZATCA reports many
mandatory fields as warnings; the severity here is the same. ``RULES`` lists
what is implemented, which is not every rule ZATCA applies.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from lxml import etree

from mcp_zatca_sa.utils.xml import nodes, parse, text

Finding = tuple[str, str, str]

_ERROR, _WARNING = "error", "warning"
_RIYADH = timezone(timedelta(hours=3))

_CODES_E = ("VATEX-SA-29", "VATEX-SA-29-7", "VATEX-SA-30")
_CODES_Z = (
    "VATEX-SA-32",
    "VATEX-SA-32(bis)",
    "VATEX-SA-33",
    "VATEX-SA-34-1",
    "VATEX-SA-34-2",
    "VATEX-SA-34-3",
    "VATEX-SA-34-4",
    "VATEX-SA-34-5",
    "VATEX-SA-35",
    "VATEX-SA-36",
    "VATEX-SA-EDU",
    "VATEX-SA-HEA",
    "VATEX-SA-MLTRY",
    "VATEX-SA-DIPLOMAT",
    "VATEX-SA-DUTYFREE",
    "VATEX-SA-ROYALDECREE",
)
_CODES = {"E": _CODES_E, "Z": _CODES_Z, "O": ("VATEX-SA-OOS",)}
_CODE_RULE = {"E": "BR-KSA-23", "Z": "BR-KSA-69", "O": "BR-KSA-24"}
_SELLER_SCHEMES = ("CRN", "MOM", "MLS", "700", "SAG", "OTH")
_BUYER_SCHEMES = (*_SELLER_SCHEMES, "TIN", "NAT", "GCC", "IQA", "PAS")
_ID_FORMATS = {
    "CRN": ("BR-KSA-F-08", r"\d{10}"),
    "700": ("BR-KSA-F-09", r"7\d{9}"),
    "TIN": ("BR-KSA-F-07", r"3\d{9}"),
    "NAT": ("BR-KSA-F-10", r"1\d{9}"),
    "IQA": ("BR-KSA-F-11", r"2\d{9}"),
}
_PLACEHOLDER = re.compile(r"01234567|12345678|23456789|76543210|87654321|98765432|(\d)\1{7}")
_AMOUNT = r"-?\d+(\.\d+)?"

RULES: tuple[str, ...] = (
    "BR-KSA-03", "BR-KSA-04", "BR-KSA-05", "BR-KSA-06", "BR-KSA-07", "BR-KSA-08",
    "BR-KSA-09", "BR-KSA-10", "BR-KSA-11", "BR-KSA-12", "BR-KSA-13", "BR-KSA-14",
    "BR-KSA-15", "BR-KSA-16", "BR-KSA-17", "BR-KSA-18", "BR-KSA-23", "BR-KSA-24",
    "BR-KSA-25", "BR-KSA-26", "BR-KSA-27", "BR-KSA-31", "BR-KSA-33", "BR-KSA-34",
    "BR-KSA-35", "BR-KSA-36", "BR-KSA-37", "BR-KSA-39", "BR-KSA-40", "BR-KSA-42",
    "BR-KSA-44", "BR-KSA-49", "BR-KSA-51", "BR-KSA-52", "BR-KSA-53", "BR-KSA-56",
    "BR-KSA-60", "BR-KSA-61", "BR-KSA-63", "BR-KSA-66", "BR-KSA-67", "BR-KSA-68",
    "BR-KSA-69", "BR-KSA-70", "BR-KSA-71", "BR-KSA-72", "BR-KSA-73", "BR-KSA-74",
    "BR-KSA-80", "BR-KSA-81", "BR-KSA-83", "BR-KSA-84", "BR-KSA-85", "BR-KSA-92",
    "BR-KSA-97", "BR-KSA-98", "BR-KSA-CL-02", "BR-KSA-CL-04", "BR-KSA-DEC-02",
    "BR-KSA-DEC-03", "BR-KSA-DEC-04", "BR-KSA-EN16931-01", "BR-KSA-EN16931-02",
    "BR-KSA-EN16931-06", "BR-KSA-EN16931-08", "BR-KSA-EN16931-09",
    "BR-KSA-EN16931-11", "BR-KSA-EN16931-12", "BR-KSA-F-01", "BR-KSA-F-02",
    "BR-KSA-F-04", "BR-KSA-F-07", "BR-KSA-F-08", "BR-KSA-F-09", "BR-KSA-F-10",
    "BR-KSA-F-11", "BR-KSA-F-13", "BR-CL-KSA-14",
)  # fmt: skip

# Rules the ZATCA stylesheet applies that are not written here. They run when
# ZATCA_SDK_PATH is set.
NOT_IMPLEMENTED: tuple[str, ...] = (
    "BR-CUSTOM-VALIDATION-01",
    "BR-KSA-19",
    "BR-KSA-20",
    "BR-KSA-21",
    "BR-KSA-22",
    "BR-KSA-28",
    "BR-KSA-29",
    "BR-KSA-30",
    "BR-KSA-75",
    "BR-KSA-76",
    "BR-KSA-77",
    "BR-KSA-78",
    "BR-KSA-79",
    "BR-KSA-82",
    "BR-KSA-86",
    "BR-KSA-87",
    "BR-KSA-88",
    "BR-KSA-89",
    "BR-KSA-90",
    "BR-KSA-91",
    "BR-KSA-93",
    "BR-KSA-94",
    "BR-KSA-95",
    "BR-KSA-96",
    "BR-KSA-99",
    "BR-KSA-CL-01",
    "BR-KSA-CL-03",
    "BR-KSA-CL-06",
    "BR-KSA-CL-07",
    "BR-KSA-DEC-01",
    "BR-KSA-DEC-06",
    "BR-KSA-EN16931-03",
    "BR-KSA-EN16931-04",
    "BR-KSA-EN16931-05",
    "BR-KSA-EN16931-07",
    "BR-KSA-F-05",
    "BR-KSA-F-06-C11",
    "BR-KSA-F-06-C12",
    "BR-KSA-F-06-C13",
    "BR-KSA-F-06-C14",
    "BR-KSA-F-06-C15",
    "BR-KSA-F-06-C16",
    "BR-KSA-F-06-C21",
    "BR-KSA-F-06-C22",
    "BR-KSA-F-06-C23",
    "BR-KSA-F-06-C24",
    "BR-KSA-F-06-C25",
    "BR-KSA-F-06-C26",
    "BR-KSA-F-06-C28",
    "BR-KSA-F-06-C29",
    "BR-KSA-F-06-C3",
    "BR-KSA-F-06-C32",
    "BR-KSA-F-06-C33",
    "BR-KSA-F-06-C34",
    "BR-KSA-F-06-C35",
    "BR-KSA-F-06-C36",
    "BR-KSA-F-06-C37",
    "BR-KSA-F-06-C38",
    "BR-KSA-F-06-C39",
    "BR-KSA-F-06-C4",
    "BR-KSA-F-06-C40",
    "BR-KSA-F-06-C5",
    "BR-KSA-F-06-C6",
    "BR-KSA-F-06-C7",
    "BR-KSA-F-06-C9",
    "BR-KSA-F-12",
)


def _number(value: str) -> Decimal | None:
    return Decimal(value) if re.fullmatch(_AMOUNT, value) else None


def _decimals(value: str) -> int:
    return len(value.partition(".")[2])


def check(xml: str | bytes, now: datetime | None = None) -> list[Finding]:
    """Return ``(rule_id, severity, message)`` for each broken rule."""
    return list(dict.fromkeys(_check(parse(xml), now or datetime.now(_RIYADH))))


def _check(root: etree._Element, now: datetime) -> Iterator[Finding]:
    transaction = text(root, "cbc:InvoiceTypeCode/@name")
    standard = transaction.startswith("01")
    simplified = transaction.startswith("02")
    type_code = text(root, "cbc:InvoiceTypeCode")

    yield from _header(root, now, transaction, type_code)
    yield from _parties(root, transaction)
    yield from _vat(root)
    yield from _amounts(root, standard)
    yield from _prepayments(root)

    if standard and type_code == "388" and not text(root, "cac:Delivery/cbc:ActualDeliveryDate"):
        yield "BR-KSA-15", _WARNING, "A standard tax invoice needs a supply date."
    supply = text(root, "cac:Delivery/cbc:ActualDeliveryDate")
    supply_end = text(root, "cac:Delivery/cbc:LatestDeliveryDate")
    if supply_end and not supply:
        yield "BR-KSA-35", _WARNING, "A supply end date needs a supply date."
    if supply_end and supply and supply_end < supply:
        yield "BR-KSA-36", _WARNING, "The supply end date is before the supply date."
    if simplified and transaction[5:6] == "1":
        if not (supply and supply_end):
            yield "BR-KSA-72", _ERROR, "A simplified summary invoice needs both supply dates."
        buyer_name = text(
            root, "cac:AccountingCustomerParty//cac:PartyLegalEntity/cbc:RegistrationName"
        )
        if not buyer_name:
            yield "BR-KSA-71", _WARNING, "A simplified summary invoice needs the buyer name."
    if simplified and not nodes(root, "cac:Signature"):
        yield "BR-KSA-60", _WARNING, "A simplified invoice needs a cryptographic stamp."


def _header(
    root: etree._Element, now: datetime, transaction: str, type_code: str
) -> Iterator[Finding]:
    if text(root, "cbc:ProfileID") != "reporting:1.0":
        yield "BR-KSA-EN16931-01", _ERROR, "Business process (BT-23) must be reporting:1.0."
    if not re.match(r"[\w.-]+", text(root, "cbc:UUID")):
        yield "BR-KSA-03", _ERROR, "The invoice needs a UUID (KSA-1)."
    issued = text(root, "cbc:IssueDate")
    try:
        issue_date = date.fromisoformat(issued) if len(issued) == 10 else None
    except ValueError:
        issue_date = None
    if issue_date is None:
        yield "BR-KSA-F-01", _ERROR, "The issue date must be formatted YYYY-MM-DD."
    elif issue_date > now.date():
        yield "BR-KSA-04", _ERROR, "The issue date is in the future."
    issue_time = text(root, "cbc:IssueTime")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d:[0-5]\dZ?", issue_time):
        yield "BR-KSA-70", _ERROR, "The issue time must be formatted hh:mm:ss."
    elif transaction.startswith("02") and issue_date is not None:
        zone = UTC if issue_time.endswith("Z") else _RIYADH
        moment = datetime.fromisoformat(f"{issued}T{issue_time.rstrip('Z')}").replace(tzinfo=zone)
        if now - moment > timedelta(days=1):
            yield "BR-KSA-98", _WARNING, "Simplified invoices are reported within 24 hours."

    if type_code not in ("388", "381", "383", "386"):
        yield "BR-KSA-05", _ERROR, "Invoice type code must be 388, 386, 383 or 381."
    if not re.fullmatch(r"0[12][01]{5}", transaction):
        yield "BR-KSA-06", _ERROR, "The transaction code (KSA-2) must be NNPNESB."
    else:
        if transaction.startswith("02") and (transaction[4] != "0" or transaction[6] != "0"):
            yield "BR-KSA-31", _ERROR, "Simplified invoices cannot be export or self-billed."
        if transaction[4] == "1" and transaction[6] == "1":
            yield "BR-KSA-07", _ERROR, "An export invoice cannot be self-billed."

    if type_code in ("381", "383"):
        if not text(root, "cac:PaymentMeans/cbc:InstructionNote"):
            yield "BR-KSA-17", _ERROR, "Credit and debit notes need a reason (KSA-10)."
        if not text(root, "cac:BillingReference/cac:InvoiceDocumentReference/cbc:ID"):
            yield "BR-KSA-56", _WARNING, "Credit and debit notes need a billing reference."
    means = text(root, "cac:PaymentMeans/cbc:PaymentMeansCode")
    if means and means not in ("10", "30", "42", "48", "1"):
        yield "BR-KSA-16", _WARNING, "Payment means code must be 10, 30, 42, 48 or 1."

    tax_currency = text(root, "cbc:TaxCurrencyCode")
    if not tax_currency:
        yield "BR-KSA-68", _ERROR, "The tax currency code (BT-6) is required."
    elif tax_currency != "SAR":
        yield "BR-KSA-EN16931-02", _ERROR, "The tax currency code (BT-6) must be SAR."

    counter = text(root, "cac:AdditionalDocumentReference[cbc:ID='ICV']/cbc:UUID")
    if not counter:
        yield "BR-KSA-33", _ERROR, "The invoice counter value (KSA-16) is required."
    elif not re.fullmatch(r"[0-9]+", counter):
        yield "BR-KSA-34", _ERROR, "The invoice counter value holds digits only."
    attachment = (
        "cac:AdditionalDocumentReference[cbc:ID='{}']/cac:Attachment/"
        "cbc:EmbeddedDocumentBinaryObject"
    )
    previous = attachment.format("PIH")
    if not text(root, previous):
        yield "BR-KSA-61", _WARNING, "The previous invoice hash (KSA-13) is required."
    elif text(root, previous + "/@mimeCode") != "text/plain":
        yield "BR-KSA-26", _WARNING, "The previous invoice hash must be text/plain."
    code = text(root, attachment.format("QR"))
    if transaction.startswith("02") and not code:
        yield "BR-KSA-27", _WARNING, "A simplified invoice needs a QR code."
    if len(code) > 1000:
        yield "BR-CL-KSA-14", _ERROR, "The QR code is longer than 1000 characters."


def _parties(root: etree._Element, transaction: str) -> Iterator[Finding]:
    standard = transaction.startswith("01")
    seller = "cac:AccountingSupplierParty/cac:Party/"
    buyer = "cac:AccountingCustomerParty/cac:Party/"
    seller_vat = text(root, seller + "cac:PartyTaxScheme/cbc:CompanyID")
    buyer_vat = text(root, buyer + "cac:PartyTaxScheme/cbc:CompanyID")
    if not seller_vat:
        yield "BR-KSA-39", _ERROR, "The seller VAT registration number is required."
    elif not re.fullmatch(r"3\d{13}3", seller_vat):
        yield "BR-KSA-40", _ERROR, "The seller VAT number is 15 digits, starting and ending with 3."
    if buyer_vat and not re.fullmatch(r"3\d{13}3", buyer_vat):
        yield "BR-KSA-44", _ERROR, "The buyer VAT number is 15 digits, starting and ending with 3."

    identifiers: list[tuple[str, str]] = []
    for prefix, rule, severity, schemes in (
        (seller, "BR-KSA-08", _WARNING, _SELLER_SCHEMES),
        (buyer, "BR-KSA-14", _ERROR, _BUYER_SCHEMES),
    ):
        found = nodes(root, prefix + "cac:PartyIdentification/cbc:ID")
        if rule == "BR-KSA-08" and len(found) != 1:
            yield rule, severity, "The seller needs exactly one other identification."
        for element in found:
            scheme, value = element.get("schemeID", ""), (element.text or "").strip()
            identifiers.append((scheme, value))
            if scheme not in schemes or not re.fullmatch(r"[a-zA-Z0-9]*", value):
                yield rule, severity, "Unknown identification scheme or non alphanumeric value."
    for scheme, value in identifiers:
        if scheme in _ID_FORMATS and value:
            rule, pattern = _ID_FORMATS[scheme]
            if not re.fullmatch(pattern, value):
                yield rule, _WARNING, f"The {scheme} identifier looks incorrect."
        if value.isdigit() and _PLACEHOLDER.search(value):
            yield "BR-KSA-F-13", _WARNING, "An identifier looks like a placeholder."

    buyer_id = text(root, buyer + "cac:PartyIdentification/cbc:ID")
    buyer_name = text(root, buyer + "cac:PartyLegalEntity/cbc:RegistrationName")
    if standard:
        if not buyer_name:
            yield "BR-KSA-42", _WARNING, "A standard invoice needs the buyer name."
        if not buyer_vat and not buyer_id:
            yield "BR-KSA-81", _WARNING, "A buyer without VAT number needs another identification."

    for prefix, rule, fields in (
        (seller, "BR-KSA-09", ("StreetName", "BuildingNumber", "CitySubdivisionName",
                               "CityName", "PostalZone")),
    ):  # fmt: skip
        if not all(text(root, f"{prefix}cac:PostalAddress/cbc:{f}") for f in fields):
            yield rule, _WARNING, "The seller address is incomplete."
    for prefix, building, postal in (
        (seller, "BR-KSA-37", "BR-KSA-66"),
        (buyer, None, "BR-KSA-67"),
    ):
        number = text(root, prefix + "cac:PostalAddress/cbc:BuildingNumber")
        zone = text(root, prefix + "cac:PostalAddress/cbc:PostalZone")
        country = text(root, prefix + "cac:PostalAddress/cac:Country/cbc:IdentificationCode")
        if building and not re.fullmatch(r"\d{4}", number):
            yield building, _WARNING, "The seller building number must be 4 digits."
        if (prefix == seller or country == "SA") and zone and not re.fullmatch(r"\d{5}", zone):
            yield postal, _WARNING, "The postal code must be 5 digits."

    address = buyer + "cac:PostalAddress/"
    country = text(root, address + "cac:Country/cbc:IdentificationCode")
    if country == "SA" and standard:
        fields = ("StreetName", "BuildingNumber", "CitySubdivisionName", "CityName", "PostalZone")
        if not all(text(root, f"{address}cbc:{f}") for f in fields):
            yield "BR-KSA-63", _WARNING, "The buyer address in Saudi Arabia is incomplete."
    elif standard and not (
        country and text(root, address + "cbc:StreetName") and text(root, address + "cbc:CityName")
    ):
        yield "BR-KSA-10", _WARNING, "The buyer address needs street, city and country."
    phone = text(root, buyer + "cac:Contact/cbc:Telephone")
    if phone and not re.fullmatch(r"(?:0|\+)\d{4,15}", phone):
        yield "BR-KSA-85", _WARNING, "The buyer telephone number format is invalid."
    contract = text(root, "cac:ContractDocumentReference/cbc:ID")
    if transaction[:2] == "01" and transaction[8:9] == "1" and not contract:
        yield "BR-KSA-92", _ERROR, "A B2G invoice needs a contract identifier."


def _vat(root: etree._Element) -> Iterator[Finding]:
    buyer = "cac:AccountingCustomerParty/cac:Party/"
    simplified = text(root, "cbc:InvoiceTypeCode/@name").startswith("02")
    for category in nodes(
        root,
        "cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory|cac:InvoiceLine/cac:Item/"
        "cac:ClassifiedTaxCategory|cac:AllowanceCharge/cac:TaxCategory|"
        "cac:InvoiceLine/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory",
    ):
        identifier = text(category, "cbc:ID")
        percent = text(category, "cbc:Percent")
        if identifier not in ("S", "Z", "E", "O"):
            yield "BR-KSA-18", _ERROR, "VAT category code must be S, Z, E or O."
        rate = _number(percent)
        if percent and (rate is None or not 0 <= rate <= 100 or _decimals(percent) > 2):
            yield "BR-KSA-DEC-02", _ERROR, "VAT rates are 0 to 100 with two decimals at most."
        elif identifier == "S" and rate is not None and rate not in (5, 15):
            yield "BR-KSA-84", _ERROR, "The standard rate accepted by ZATCA is 5 or 15."
        elif identifier == "O" and rate:
            yield "BR-KSA-11", _ERROR, "An out of scope category has a zero rate."

    for category in nodes(root, "cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory"):
        identifier = text(category, "cbc:ID")
        if identifier not in _CODES:
            continue
        code = text(category, "cbc:TaxExemptionReasonCode").upper()
        if not text(category, "cbc:TaxExemptionReason"):
            yield "BR-KSA-83", _WARNING, "Z, E and O need a VAT exemption reason text."
        if not code:
            yield _CODE_RULE[identifier], _WARNING, "A VAT exemption reason code is required."
        elif code not in {c.upper() for c in _CODES[identifier]}:
            yield "BR-KSA-CL-04", _WARNING, "Unknown VAT exemption reason code for the category."
        if code in ("VATEX-SA-EDU", "VATEX-SA-HEA"):
            if text(root, buyer + "cac:PartyIdentification/cbc:ID/@schemeID") != "NAT":
                yield "BR-KSA-49", _ERROR, "Private education and health need the buyer NAT id."
            if simplified and not text(root, buyer + "cac:PartyLegalEntity/cbc:RegistrationName"):
                yield "BR-KSA-25", _WARNING, "Private education and health need the buyer name."


def _amounts(root: etree._Element, standard: bool) -> Iterator[Finding]:
    currency = text(root, "cbc:DocumentCurrencyCode")
    with_breakdown = nodes(root, "cac:TaxTotal[cac:TaxSubtotal]")
    without = nodes(root, "cac:TaxTotal[not(cac:TaxSubtotal)]")
    if len(with_breakdown) != 1:
        yield "BR-KSA-EN16931-08", _WARNING, "Exactly one VAT total carries the breakdown."
    if len(without) != 1:
        yield "BR-KSA-EN16931-09", _WARNING, "Exactly one VAT total in SAR has no breakdown."
    if currency != "SAR" and with_breakdown and without:
        document = _number(text(with_breakdown[0], "cbc:TaxAmount"))
        accounting = _number(text(without[0], "cbc:TaxAmount"))
        if document and accounting and document == accounting:
            yield "BR-KSA-97", _WARNING, "The VAT total in SAR equals the foreign currency total."
    sar_amounts = [e for total in without for e in nodes(total, "cbc:TaxAmount")]
    for element in root.iter():
        used = element.get("currencyID")
        if used and used != currency and element not in sar_amounts:
            yield "BR-KSA-CL-02", _ERROR, "All amounts use the invoice currency."
            break
    for element in nodes(root, "//cbc:Amount|//cbc:TaxAmount|//cbc:TaxableAmount"):
        value = _number((element.text or "").strip())
        if value is not None and value < 0:
            yield "BR-KSA-F-04", _ERROR, "Amounts must be positive."
            break
    for element in nodes(root, "cac:AllowanceCharge/cbc:ChargeIndicator"):
        if (element.text or "").strip() not in ("false", "true"):
            yield "BR-KSA-F-02", _ERROR, "The charge indicator is true or false."
    for element in nodes(root, "cac:InvoiceLine/cac:Price/cac:AllowanceCharge"):
        if text(element, "cbc:ChargeIndicator") != "false":
            yield "BR-KSA-EN16931-06", _ERROR, "No charge is allowed at price level."

    for line in nodes(root, "cac:InvoiceLine"):
        vat = text(line, "cac:TaxTotal/cbc:TaxAmount")
        total = text(line, "cac:TaxTotal/cbc:RoundingAmount")
        net = _number(text(line, "cbc:LineExtensionAmount"))
        if standard and not vat:
            yield "BR-KSA-52", _ERROR, "Standard invoices need the VAT amount of each line."
        if standard and not total:
            yield "BR-KSA-53", _ERROR, "Standard invoices need the amount with VAT of each line."
        if _decimals(vat) > 2:
            yield "BR-KSA-DEC-03", _WARNING, "Line VAT amount has two decimals at most."
        if _decimals(total) > 2:
            yield "BR-KSA-DEC-04", _WARNING, "Line amount with VAT has two decimals at most."
        vat_value, total_value = _number(vat), _number(total)
        if None not in (net, vat_value, total_value) and total_value != net + vat_value:  # type: ignore[operator]
            yield "BR-KSA-51", _WARNING, "Line amount with VAT must equal net amount plus VAT."
        base = text(line, "cac:Price/cbc:BaseQuantity")
        base_value = _number(base) if base else Decimal(1)
        if base and (base_value is None or base_value <= 0):
            yield "BR-KSA-EN16931-12", _ERROR, "Base quantity must be above zero."
            continue
        quantity = _number(text(line, "cbc:InvoicedQuantity"))
        price = _number(text(line, "cac:Price/cbc:PriceAmount"))
        if None in (net, quantity, price) or not base_value:
            continue
        adjustment = Decimal(0)
        for extra in nodes(line, "cac:AllowanceCharge"):
            amount = _number(text(extra, "cbc:Amount")) or Decimal(0)
            adjustment += amount if text(extra, "cbc:ChargeIndicator") == "true" else -amount
        try:
            expected = quantity * price / base_value + adjustment  # type: ignore[operator]
        except InvalidOperation:
            continue
        if abs(expected - net) > Decimal("0.01"):  # type: ignore[operator]
            yield "BR-KSA-EN16931-11", _WARNING, "Line net amount does not match quantity x price."


def _prepayments(root: etree._Element) -> Iterator[Finding]:
    total = "cac:LegalMonetaryTotal/cbc:PrepaidAmount"
    prepaid = _number(text(root, total)) or Decimal(0)
    advances = nodes(root, "cac:InvoiceLine[cac:DocumentReference]")
    if not advances:
        return
    adjusted = Decimal(0)
    for line in advances:
        if text(line, "cac:DocumentReference/cbc:DocumentTypeCode") != "386":
            yield "BR-KSA-74", _ERROR, "A prepayment reference has document type 386."
        required = (
            "cac:DocumentReference/cbc:ID",
            "cac:DocumentReference/cbc:IssueDate",
            "cac:DocumentReference/cbc:IssueTime",
            "cac:TaxTotal/cac:TaxSubtotal/cbc:TaxableAmount",
            "cac:TaxTotal/cac:TaxSubtotal/cbc:TaxAmount",
        )
        if not all(text(line, path) for path in required):
            yield "BR-KSA-73", _WARNING, "A prepayment line is incomplete."
        for path in required[3:]:
            adjusted += _number(text(line, path)) or Decimal(0)
    if abs(adjusted - prepaid) > Decimal("0.01"):
        yield "BR-KSA-80", _WARNING, "Prepaid amount must equal the prepayment lines."
