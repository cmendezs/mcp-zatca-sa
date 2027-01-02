"""ZATCA UBL 2.1: every document type uses the ``Invoice`` root.

The XML standard 1.2 (chapter 1) sets the minimum fields and lets suppliers add
further UBL fields. Fields it does not list are therefore written in their UBL 2.1
place. A field with no place in a ZATCA invoice is refused, never dropped.
"""

from __future__ import annotations

from datetime import date, time
from decimal import Decimal
from typing import Any

from lxml import etree
from mcp_einvoicing_core.wire_formats import EN16931UBLParser, EN16931UBLSerializer

from mcp_zatca_sa.models.invoice import (
    Prepayment,
    ZatcaAddress,
    ZatcaInvoice,
    ZatcaParty,
)
from mcp_zatca_sa.models.totals import check_decimals, round2
from mcp_zatca_sa.utils.xml import NS, nodes, parse, text


def _add(parent: etree._Element, tag: str, value: object = None, /, **attrs: str) -> etree._Element:
    prefix, local = tag.split(":")
    element = etree.SubElement(parent, f"{{{NS[prefix]}}}{local}", attrs)
    if value is not None:
        element.text = str(value)
    return element


def _opt(parent: etree._Element, name: str, value: object) -> None:
    if value not in (None, ""):
        _add(parent, name, value)


def _money(parent: etree._Element, name: str, value: Decimal, currency: str) -> None:
    _add(parent, name, f"{round2(value):f}", currencyID=currency)


def _plain(value: Decimal) -> str:
    return f"{value:f}"


def _clock(value: time) -> str:
    return value.strftime("%H:%M:%S") + ("Z" if value.utcoffset() is not None else "")


def _time_fits(value: time) -> bool:
    offset = value.utcoffset()
    return not value.microsecond and (offset is None or not offset.total_seconds())


def _identifiers(party: ZatcaParty) -> list[tuple[str, str | None, str | None]]:
    """The party's (id, schemeID, schemeName) entries, ``other_id`` first.

    ``other_id`` and ``identifiers`` both hold BT-29 / BT-46, so an identifier
    given in both is one entry.
    """
    entries = list(
        dict.fromkeys((i.id, i.scheme_id or None, i.scheme_name or None) for i in party.identifiers)
    )
    if party.other_id:
        key = (party.other_id, party.other_id_scheme or None)
        same = [e for e in entries if e[:2] == key]
        first = same[0] if same else (*key, None)
        entries = [first, *(e for e in entries if e != first)]
    return entries


def _refuse_unwritable(invoice: ZatcaInvoice) -> None:
    """Raise on a value that the XML cannot carry, naming the field."""
    sar = invoice.tax_total if invoice.currency_code == "SAR" else invoice.tax_total_sar
    means = invoice.payment_means
    problems: list[str] = []
    if invoice.vat_accounting_currency_code not in (None, "SAR"):
        problems.append("vat_accounting_currency_code (must be SAR, BR-KSA-EN16931-02)")
    if invoice.currency_code == "SAR" and invoice.tax_total_sar not in (None, sar):
        problems.append("tax_total_sar (differs from tax_total on a SAR invoice)")
    if invoice.tax_total_in_accounting_currency not in (None, sar):
        problems.append("tax_total_in_accounting_currency (give the SAR total in tax_total_sar)")
    if means and means.creditor_id:
        problems.append(
            "payment_means.creditor_id (would be a second seller identification, BR-KSA-08)"
        )
    if invoice.preceding_invoice_date and not invoice.preceding_invoice_reference:
        problems.append("preceding_invoice_date (needs preceding_invoice_reference)")
    for name, party in (("seller", invoice.seller), ("buyer", invoice.buyer)):
        if party is None:
            continue
        if party.other_id_scheme and not party.other_id:
            problems.append(f"{name}.other_id_scheme (needs other_id)")
        if len(_identifiers(party)) > 1:
            # BR-KSA-08 for the seller. The ZATCA SDK 3.4.9 Schematron stops with a
            # runtime error on two identifications of either party.
            rule = "BR-KSA-08" if name == "seller" else "BT-46"
            problems.append(
                f"{name}.identifiers (one other identification only, {rule}; "
                "other_id and identifiers count together)"
            )
        if party.electronic_address_scheme and not party.electronic_address:
            problems.append(f"{name}.electronic_address_scheme (needs electronic_address)")
    allowances = [("allowances_charges", invoice.allowances_charges)]
    for i, line in enumerate(invoice.line_items):
        allowances.append((f"line_items[{i}].line_allowances", line.line_allowances))
        if line.standard_article_id_scheme and not line.standard_article_id:
            problems.append(
                f"line_items[{i}].standard_article_id_scheme (needs standard_article_id)"
            )
    for path, items in allowances:
        problems += [
            f"{path}[{i}].tax_rate (category O carries no rate)"
            for i, item in enumerate(items)
            if item.tax_category == "O" and item.tax_rate
        ]
    times = [("issue_time", invoice.issue_time)] + [
        (f"prepayments[{i}].issue_time", p.issue_time) for i, p in enumerate(invoice.prepayments)
    ]
    problems += [
        f"{name} (whole seconds, local or UTC only)"
        for name, value in times
        if not _time_fits(value)
    ]
    if problems:
        raise ValueError(f"Cannot be written to a ZATCA invoice: {'; '.join(problems)}.")


class ZatcaUBLSerializer(EN16931UBLSerializer):
    """Unsigned ZATCA invoice XML, in UBL 2.1 element order."""

    _credit_note_as_invoice = True

    def serialize(self, invoice: ZatcaInvoice) -> bytes:  # type: ignore[override]
        check_decimals(invoice.model_dump())
        _refuse_unwritable(invoice)
        return bytes(
            etree.tostring(self._build_root(invoice), xml_declaration=True, encoding="UTF-8")
        )

    def _build_root(self, invoice: ZatcaInvoice) -> etree._Element:  # type: ignore[override]
        nsmap: dict[str | None, str] = {None: NS["ubl"]}
        nsmap.update({k: NS[k] for k in ("cac", "cbc", "ext")})
        root = etree.Element(f"{{{NS['ubl']}}}Invoice", nsmap=nsmap)  # type: ignore[arg-type]
        currency = invoice.currency_code
        _opt(root, "cbc:CustomizationID", invoice.profile)
        _opt(root, "cbc:ProfileID", invoice.business_process)
        _add(root, "cbc:ID", invoice.invoice_number)
        _add(root, "cbc:UUID", invoice.document_uuid)
        _add(root, "cbc:IssueDate", invoice.invoice_date.isoformat())
        _add(root, "cbc:IssueTime", _clock(invoice.issue_time))
        _opt(root, "cbc:DueDate", invoice.due_date)
        _add(root, "cbc:InvoiceTypeCode", invoice.invoice_type_code, name=invoice.transaction_code)
        _opt(root, "cbc:Note", invoice.note)
        _add(root, "cbc:DocumentCurrencyCode", currency)
        _add(root, "cbc:TaxCurrencyCode", "SAR")
        _opt(root, "cbc:BuyerReference", invoice.buyer_reference)
        if invoice.billing_period_start or invoice.billing_period_end:
            period = _add(root, "cac:InvoicePeriod")
            _opt(period, "cbc:StartDate", invoice.billing_period_start)
            _opt(period, "cbc:EndDate", invoice.billing_period_end)
        if invoice.purchase_order_reference:
            _add(_add(root, "cac:OrderReference"), "cbc:ID", invoice.purchase_order_reference)
        if invoice.preceding_invoice_reference:
            billing = _add(_add(root, "cac:BillingReference"), "cac:InvoiceDocumentReference")
            _add(billing, "cbc:ID", invoice.preceding_invoice_reference)
            _opt(billing, "cbc:IssueDate", invoice.preceding_invoice_date)
        if invoice.contract_reference:
            contract = _add(root, "cac:ContractDocumentReference")
            _add(contract, "cbc:ID", invoice.contract_reference)

        counter = _add(root, "cac:AdditionalDocumentReference")
        _add(counter, "cbc:ID", "ICV")
        _add(counter, "cbc:UUID", invoice.invoice_counter_value)
        previous = _add(root, "cac:AdditionalDocumentReference")
        _add(previous, "cbc:ID", "PIH")
        _add(
            _add(previous, "cac:Attachment"),
            "cbc:EmbeddedDocumentBinaryObject",
            invoice.previous_invoice_hash,
            mimeCode="text/plain",
        )
        if invoice.project_reference:
            _add(_add(root, "cac:ProjectReference"), "cbc:ID", invoice.project_reference)

        self._party(root, "cac:AccountingSupplierParty", invoice.seller)
        self._party(root, "cac:AccountingCustomerParty", invoice.buyer)

        if invoice.delivery_date or invoice.supply_end_date:
            delivery = _add(root, "cac:Delivery")
            _opt(delivery, "cbc:ActualDeliveryDate", invoice.delivery_date)
            _opt(delivery, "cbc:LatestDeliveryDate", invoice.supply_end_date)

        self._payment(root, invoice)

        for item in invoice.allowances_charges:
            self._build_allowance_charge(root, item, currency)

        sar = invoice.tax_total if currency == "SAR" else invoice.tax_total_sar
        if sar is None:
            raise ValueError("tax_total_sar is required when the currency is not SAR.")
        _money(_add(root, "cac:TaxTotal"), "cbc:TaxAmount", sar, "SAR")
        total = _add(root, "cac:TaxTotal")
        _money(total, "cbc:TaxAmount", invoice.tax_total, currency)
        for line in invoice.tax_lines:
            subtotal = _add(total, "cac:TaxSubtotal")
            _money(subtotal, "cbc:TaxableAmount", line.taxable_amount, currency)
            _money(subtotal, "cbc:TaxAmount", line.tax_amount, currency)
            self._category(
                subtotal,
                "cac:TaxCategory",
                line.category,
                line.rate,
                line.exemption_reason_code,
                line.exemption_reason,
            )

        self._build_monetary_total(root, invoice)
        self._lines(root, invoice)
        return root

    def _payment(self, root: etree._Element, invoice: ZatcaInvoice) -> None:
        means = invoice.payment_means
        if not (means or invoice.issuance_reason or invoice.payment_terms):
            return
        element = _add(root, "cac:PaymentMeans")
        _add(element, "cbc:PaymentMeansCode", means.type_code if means else "1")
        _opt(element, "cbc:InstructionNote", invoice.issuance_reason)
        if means:
            _opt(element, "cbc:PaymentID", means.payment_id)
        account = (means.iban, means.account_name, means.bic) if means else (None, None, None)
        if any(account) or invoice.payment_terms:
            payee = _add(element, "cac:PayeeFinancialAccount")
            _opt(payee, "cbc:ID", account[0])
            _opt(payee, "cbc:Name", account[1])
            # KSA-22, at the path the data dictionary gives.
            _opt(payee, "cbc:PaymentNote", invoice.payment_terms)
            if account[2]:
                _add(_add(payee, "cac:FinancialInstitutionBranch"), "cbc:ID", account[2])
        if means and (means.mandate_reference or means.debited_account_id):
            mandate = _add(element, "cac:PaymentMandate")
            _opt(mandate, "cbc:ID", means.mandate_reference)
            if means.debited_account_id:
                payer = _add(mandate, "cac:PayerFinancialAccount")
                _add(payer, "cbc:ID", means.debited_account_id)

    def _category(
        self,
        parent: etree._Element,
        name: str,
        category: str,
        rate: Decimal,
        code: str | None = None,
        reason: str | None = None,
    ) -> None:
        element = _add(parent, name)
        _add(element, "cbc:ID", category)
        _add(element, "cbc:Percent", f"{round2(rate):f}")
        _opt(element, "cbc:TaxExemptionReasonCode", code)
        _opt(element, "cbc:TaxExemptionReason", reason)
        _add(_add(element, "cac:TaxScheme"), "cbc:ID", "VAT")

    def _party(self, root: etree._Element, wrapper: str, party: ZatcaParty | None) -> None:
        outer = _add(root, wrapper)
        if party is None:
            return
        element = _add(outer, "cac:Party")
        if party.electronic_address:
            _add(
                element,
                "cbc:EndpointID",
                party.electronic_address,
                **(
                    {"schemeID": party.electronic_address_scheme}
                    if party.electronic_address_scheme
                    else {}
                ),
            )
        for value, scheme_id, scheme_name in _identifiers(party):
            attributes = {"schemeID": scheme_id, "schemeName": scheme_name}
            _add(
                _add(element, "cac:PartyIdentification"),
                "cbc:ID",
                value,
                **{k: v for k, v in attributes.items() if v},
            )
        if party.address:
            self._address(element, party.address)
        if party.vat_id:
            scheme = _add(element, "cac:PartyTaxScheme")
            _add(scheme, "cbc:CompanyID", party.vat_id)
            _add(_add(scheme, "cac:TaxScheme"), "cbc:ID", "VAT")
        if party.name or party.legal_registration_id:
            legal = _add(element, "cac:PartyLegalEntity")
            _opt(legal, "cbc:RegistrationName", party.name)
            if party.legal_registration_id:
                # BT-30 / BT-47. No ZATCA rule covers it, and it does not replace
                # the other identification of BR-KSA-08 and BR-KSA-14.
                icd = party.legal_registration_id_scheme
                _add(
                    legal,
                    "cbc:CompanyID",
                    party.legal_registration_id,
                    **({"schemeID": icd} if icd else {}),
                )
        if party.contact_name or party.contact_phone or party.contact_email:
            contact = _add(element, "cac:Contact")
            _opt(contact, "cbc:Name", party.contact_name)
            _opt(contact, "cbc:Telephone", party.contact_phone)
            _opt(contact, "cbc:ElectronicMail", party.contact_email)

    def _address(self, party: etree._Element, address: ZatcaAddress) -> None:
        element = _add(party, "cac:PostalAddress")
        for name, value in (
            ("cbc:StreetName", address.line_one),
            ("cbc:AdditionalStreetName", address.line_two),
            ("cbc:BuildingNumber", address.building_number),
            ("cbc:PlotIdentification", address.additional_number),
            ("cbc:CitySubdivisionName", address.district),
            ("cbc:CityName", address.city),
            ("cbc:PostalZone", address.postcode),
            ("cbc:CountrySubentity", address.region),
        ):
            _opt(element, name, value)
        _add(_add(element, "cac:Country"), "cbc:IdentificationCode", address.country_code)

    def _lines(self, root: etree._Element, invoice: ZatcaInvoice) -> None:
        currency = invoice.currency_code
        for line in invoice.line_items:
            element = _add(root, "cac:InvoiceLine")
            _add(element, "cbc:ID", line.line_id)
            _add(element, "cbc:InvoicedQuantity", _plain(line.quantity), unitCode=line.unit_code)
            _money(element, "cbc:LineExtensionAmount", line.line_net_amount, currency)
            _opt(element, "cbc:AccountingCost", line.buyer_accounting_reference)
            for item in line.line_allowances:
                self._build_allowance_charge(element, item, currency)
            vat = round2(line.line_net_amount * line.tax_rate / 100)
            tax = _add(element, "cac:TaxTotal")
            _money(tax, "cbc:TaxAmount", vat, currency)
            _money(tax, "cbc:RoundingAmount", line.line_net_amount + vat, currency)
            goods = _add(element, "cac:Item")
            _opt(goods, "cbc:Description", line.description)
            _add(goods, "cbc:Name", line.name)
            for tag, identifier in (
                ("cac:BuyersItemIdentification", line.buyer_article_id),
                ("cac:SellersItemIdentification", line.seller_article_id),
            ):
                if identifier:
                    _add(_add(goods, tag), "cbc:ID", identifier)
            if line.standard_article_id:
                scheme = line.standard_article_id_scheme
                _add(
                    _add(goods, "cac:StandardItemIdentification"),
                    "cbc:ID",
                    line.standard_article_id,
                    **({"schemeID": scheme} if scheme else {}),
                )
            self._category(goods, "cac:ClassifiedTaxCategory", line.tax_category, line.tax_rate)
            price = _add(element, "cac:Price")
            _add(price, "cbc:PriceAmount", _plain(line.unit_price), currencyID=currency)
            if line.unit_price_base_quantity != 1:
                _add(
                    price,
                    "cbc:BaseQuantity",
                    _plain(line.unit_price_base_quantity),
                    unitCode=line.unit_code,
                )
        number = len(invoice.line_items)
        for offset, advance in enumerate(invoice.prepayments, 1):
            self._prepayment_line(root, str(number + offset), advance, currency)

    def _prepayment_line(
        self, root: etree._Element, line_id: str, advance: Prepayment, currency: str
    ) -> None:
        zero = Decimal("0")
        element = _add(root, "cac:InvoiceLine")
        _add(element, "cbc:ID", line_id)
        # Not "0": the ZATCA rule BR-22 takes that text for a missing quantity.
        _add(element, "cbc:InvoicedQuantity", "0.00", unitCode="PCE")
        _money(element, "cbc:LineExtensionAmount", zero, currency)
        reference = _add(element, "cac:DocumentReference")
        _add(reference, "cbc:ID", advance.invoice_id)
        _opt(reference, "cbc:UUID", advance.uuid)
        _add(reference, "cbc:IssueDate", advance.issue_date.isoformat())
        _add(reference, "cbc:IssueTime", _clock(advance.issue_time))
        _add(reference, "cbc:DocumentTypeCode", "386")
        tax = _add(element, "cac:TaxTotal")
        _money(tax, "cbc:TaxAmount", zero, currency)
        _money(tax, "cbc:RoundingAmount", zero, currency)
        subtotal = _add(tax, "cac:TaxSubtotal")
        _money(subtotal, "cbc:TaxableAmount", advance.taxable_amount, currency)
        _money(subtotal, "cbc:TaxAmount", advance.tax_amount, currency)
        self._category(subtotal, "cac:TaxCategory", advance.tax_category, advance.tax_rate)
        goods = _add(element, "cac:Item")
        _add(goods, "cbc:Name", f"Prepayment {advance.invoice_id}")
        self._category(goods, "cac:ClassifiedTaxCategory", advance.tax_category, advance.tax_rate)
        _money(_add(element, "cac:Price"), "cbc:PriceAmount", zero, currency)


class ZatcaUBLParser(EN16931UBLParser):
    """Read ZATCA invoice XML back into :class:`ZatcaInvoice`."""

    def parse(self, xml_bytes: bytes) -> ZatcaInvoice:
        root = parse(xml_bytes)
        base = self._extract(root).model_dump()
        for key in ("seller", "buyer", "tax_lines", "line_items"):
            base.pop(key)
        prepayments: list[dict[str, Any]] = []
        lines = []
        core = self._extract(root)
        for element, line in zip(nodes(root, "cac:InvoiceLine"), core.line_items, strict=True):
            if text(element, "cac:DocumentReference/cbc:DocumentTypeCode") == "386":
                subtotal = "cac:TaxTotal/cac:TaxSubtotal/"
                prepayments.append(
                    {
                        "invoice_id": text(element, "cac:DocumentReference/cbc:ID"),
                        "uuid": text(element, "cac:DocumentReference/cbc:UUID") or None,
                        "issue_date": date.fromisoformat(
                            text(element, "cac:DocumentReference/cbc:IssueDate")
                        ),
                        "issue_time": time.fromisoformat(
                            text(element, "cac:DocumentReference/cbc:IssueTime")
                        ),
                        "taxable_amount": text(element, subtotal + "cbc:TaxableAmount"),
                        "tax_amount": text(element, subtotal + "cbc:TaxAmount"),
                        "tax_category": text(element, subtotal + "cac:TaxCategory/cbc:ID"),
                        "tax_rate": text(element, subtotal + "cac:TaxCategory/cbc:Percent"),
                    }
                )
            else:
                lines.append(line)

        sar = text(root, "cac:TaxTotal[not(cac:TaxSubtotal)]/cbc:TaxAmount")
        base.update(
            seller=self._zatca_party(root, "cac:AccountingSupplierParty"),
            buyer=self._zatca_party(root, "cac:AccountingCustomerParty"),
            line_items=lines,
            tax_lines=core.tax_lines,
            prepayments=prepayments,
            tax_total=text(root, "cac:TaxTotal[cac:TaxSubtotal]/cbc:TaxAmount"),
            tax_total_sar=sar or None,
            document_uuid=text(root, "cbc:UUID"),
            issue_time=text(root, "cbc:IssueTime"),
            transaction_code=text(root, "cbc:InvoiceTypeCode/@name"),
            invoice_counter_value=text(
                root, "cac:AdditionalDocumentReference[cbc:ID='ICV']/cbc:UUID"
            ),
            previous_invoice_hash=text(
                root,
                "cac:AdditionalDocumentReference[cbc:ID='PIH']//cbc:EmbeddedDocumentBinaryObject",
            ),
            delivery_date=text(root, "cac:Delivery/cbc:ActualDeliveryDate") or None,
            supply_end_date=text(root, "cac:Delivery/cbc:LatestDeliveryDate") or None,
            issuance_reason=text(root, "cac:PaymentMeans/cbc:InstructionNote") or None,
        )
        note = text(root, "cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:PaymentNote")
        if note:
            base["payment_terms"] = note
        return ZatcaInvoice.model_validate(base)

    def _zatca_party(self, root: etree._Element, wrapper: str) -> dict[str, Any] | None:
        base = wrapper + "/cac:Party/"
        if not nodes(root, wrapper + "/cac:Party"):
            return None
        address = base + "cac:PostalAddress/"
        postal = None
        if nodes(root, base + "cac:PostalAddress"):
            postal = {
                "line_one": text(root, address + "cbc:StreetName"),
                "line_two": text(root, address + "cbc:AdditionalStreetName") or None,
                "building_number": text(root, address + "cbc:BuildingNumber") or None,
                "additional_number": text(root, address + "cbc:PlotIdentification") or None,
                "district": text(root, address + "cbc:CitySubdivisionName") or None,
                "city": text(root, address + "cbc:CityName"),
                "postcode": text(root, address + "cbc:PostalZone"),
                "region": text(root, address + "cbc:CountrySubentity") or None,
                "country_code": text(root, address + "cac:Country/cbc:IdentificationCode") or "SA",
            }
        identifier = base + "cac:PartyIdentification/cbc:ID"
        identifiers = [
            {
                "id": (element.text or "").strip(),
                "scheme_id": element.get("schemeID") or None,
                "scheme_name": element.get("schemeName") or None,
            }
            for element in nodes(root, identifier)
            if (element.text or "").strip()
        ]
        # One plain identification is fully described by other_id.
        if len(identifiers) == 1 and not identifiers[0]["scheme_name"]:
            identifiers = []
        endpoint = base + "cbc:EndpointID"
        company = base + "cac:PartyLegalEntity/cbc:CompanyID"
        contact = base + "cac:Contact/"
        return {
            "legal_registration_id": text(root, company) or None,
            "legal_registration_id_scheme": text(root, company + "/@schemeID") or None,
            "electronic_address": text(root, endpoint) or None,
            "electronic_address_scheme": text(root, endpoint + "/@schemeID") or None,
            "contact_name": text(root, contact + "cbc:Name") or None,
            "contact_phone": text(root, contact + "cbc:Telephone") or None,
            "contact_email": text(root, contact + "cbc:ElectronicMail") or None,
            "name": text(root, base + "cac:PartyLegalEntity/cbc:RegistrationName"),
            "vat_id": text(root, base + "cac:PartyTaxScheme/cbc:CompanyID") or None,
            "other_id": text(root, identifier) or None,
            "other_id_scheme": text(root, identifier + "/@schemeID") or None,
            "identifiers": identifiers,
            "address": postal,
        }
