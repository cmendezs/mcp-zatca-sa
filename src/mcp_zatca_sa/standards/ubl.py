"""ZATCA UBL 2.1: every document type uses the ``Invoice`` root."""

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
from mcp_zatca_sa.models.totals import round2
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


class ZatcaUBLSerializer(EN16931UBLSerializer):
    """Unsigned ZATCA invoice XML, in UBL 2.1 element order."""

    _credit_note_as_invoice = True

    def serialize(self, invoice: ZatcaInvoice) -> bytes:  # type: ignore[override]
        return bytes(
            etree.tostring(self._build_root(invoice), xml_declaration=True, encoding="UTF-8")
        )

    def _build_root(self, invoice: ZatcaInvoice) -> etree._Element:  # type: ignore[override]
        nsmap: dict[str | None, str] = {None: NS["ubl"]}
        nsmap.update({k: NS[k] for k in ("cac", "cbc", "ext")})
        root = etree.Element(f"{{{NS['ubl']}}}Invoice", nsmap=nsmap)  # type: ignore[arg-type]
        currency = invoice.currency_code
        _opt(root, "cbc:ProfileID", invoice.business_process)
        _add(root, "cbc:ID", invoice.invoice_number)
        _add(root, "cbc:UUID", invoice.document_uuid)
        _add(root, "cbc:IssueDate", invoice.invoice_date.isoformat())
        _add(root, "cbc:IssueTime", invoice.issue_time.strftime("%H:%M:%S"))
        _add(root, "cbc:InvoiceTypeCode", invoice.invoice_type_code, name=invoice.transaction_code)
        _opt(root, "cbc:Note", invoice.note)
        _add(root, "cbc:DocumentCurrencyCode", currency)
        _add(root, "cbc:TaxCurrencyCode", "SAR")
        if invoice.purchase_order_reference:
            _add(_add(root, "cac:OrderReference"), "cbc:ID", invoice.purchase_order_reference)
        if invoice.preceding_invoice_reference:
            billing = _add(_add(root, "cac:BillingReference"), "cac:InvoiceDocumentReference")
            _add(billing, "cbc:ID", invoice.preceding_invoice_reference)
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

        self._party(root, "cac:AccountingSupplierParty", invoice.seller)
        self._party(root, "cac:AccountingCustomerParty", invoice.buyer)

        if invoice.delivery_date or invoice.supply_end_date:
            delivery = _add(root, "cac:Delivery")
            _opt(delivery, "cbc:ActualDeliveryDate", invoice.delivery_date)
            _opt(delivery, "cbc:LatestDeliveryDate", invoice.supply_end_date)

        means = invoice.payment_means
        if means or invoice.issuance_reason:
            element = _add(root, "cac:PaymentMeans")
            _add(element, "cbc:PaymentMeansCode", means.type_code if means else "1")
            _opt(element, "cbc:InstructionNote", invoice.issuance_reason)
            if means and means.iban:
                _add(_add(element, "cac:PayeeFinancialAccount"), "cbc:ID", means.iban)
        if invoice.payment_terms:
            _add(_add(root, "cac:PaymentTerms"), "cbc:Note", invoice.payment_terms)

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
        if party.other_id:
            identification = _add(element, "cac:PartyIdentification")
            _add(identification, "cbc:ID", party.other_id, schemeID=party.other_id_scheme or "")
        if party.address:
            self._address(element, party.address)
        if party.vat_id:
            scheme = _add(element, "cac:PartyTaxScheme")
            _add(scheme, "cbc:CompanyID", party.vat_id)
            _add(_add(scheme, "cac:TaxScheme"), "cbc:ID", "VAT")
        if party.name:
            legal = _add(element, "cac:PartyLegalEntity")
            _add(legal, "cbc:RegistrationName", party.name)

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
            for item in line.line_allowances:
                self._build_allowance_charge(element, item, currency)
            vat = round2(line.line_net_amount * line.tax_rate / 100)
            tax = _add(element, "cac:TaxTotal")
            _money(tax, "cbc:TaxAmount", vat, currency)
            _money(tax, "cbc:RoundingAmount", line.line_net_amount + vat, currency)
            goods = _add(element, "cac:Item")
            _add(goods, "cbc:Name", line.name)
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
        _add(element, "cbc:InvoicedQuantity", "0", unitCode="PCE")
        _money(element, "cbc:LineExtensionAmount", zero, currency)
        reference = _add(element, "cac:DocumentReference")
        _add(reference, "cbc:ID", advance.invoice_id)
        _opt(reference, "cbc:UUID", advance.uuid)
        _add(reference, "cbc:IssueDate", advance.issue_date.isoformat())
        _add(reference, "cbc:IssueTime", advance.issue_time.strftime("%H:%M:%S"))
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
                            text(element, "cac:DocumentReference/cbc:IssueTime").rstrip("Z")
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
            issue_time=text(root, "cbc:IssueTime").rstrip("Z"),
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
        return {
            "name": text(root, base + "cac:PartyLegalEntity/cbc:RegistrationName"),
            "vat_id": text(root, base + "cac:PartyTaxScheme/cbc:CompanyID") or None,
            "other_id": text(root, identifier) or None,
            "other_id_scheme": text(root, identifier + "/@schemeID") or None,
            "address": postal,
        }
