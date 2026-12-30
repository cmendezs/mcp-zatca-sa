"""Saudi invoice model, on the EN 16931 invoice tree.

The ZATCA XML Implementation Standard 1.2 (2023-05-19) is a KSA profile of
EN 16931-1:2017. The model carries the fields; the KSA business rules are checked
on the XML by :mod:`mcp_zatca_sa.validators`.
"""

from __future__ import annotations

from datetime import date, time
from decimal import Decimal
from typing import Literal

from mcp_einvoicing_core.en16931 import EN16931Address, EN16931Invoice, EN16931Party
from pydantic import BaseModel, Field

# KSA-2 structure NNPNESB (rule BR-KSA-06).
_TRANSACTION_CODE = r"^0[12][01]{5}$"


class ZatcaAddress(EN16931Address):
    """Postal address with the KSA fields."""

    building_number: str | None = Field(None, description="KSA-17 / KSA-18")
    district: str | None = Field(None, description="KSA-3 / KSA-4")
    additional_number: str | None = Field(None, description="KSA-23 / KSA-19")


class ZatcaParty(EN16931Party):
    """Seller or buyer. A buyer on a simplified invoice may have no address."""

    address: ZatcaAddress | None = None  # type: ignore[assignment]
    other_id: str | None = Field(None, description="BT-29 / BT-46")
    other_id_scheme: str | None = Field(None, description="Scheme of other_id, e.g. CRN")


class Prepayment(BaseModel):
    """One advance payment invoice adjusted on the final invoice (KSA-26 to KSA-34)."""

    invoice_id: str
    uuid: str | None = None
    issue_date: date
    issue_time: time
    taxable_amount: Decimal
    tax_amount: Decimal
    tax_category: str = "S"
    tax_rate: Decimal


class ZatcaInvoice(EN16931Invoice):
    """EN 16931 invoice with the KSA fields."""

    profile: str = Field("", description="BT-24. ZATCA defines no CustomizationID")
    business_process: str | None = Field("reporting:1.0", description="BT-23")
    invoice_type_code: str = "388"
    currency_code: str = "SAR"
    document_uuid: str = Field(..., pattern=r"^[A-Za-z0-9-]+$", description="KSA-1")
    issue_time: time = Field(..., description="KSA-25")
    transaction_code: str = Field(..., pattern=_TRANSACTION_CODE, description="KSA-2")
    invoice_counter_value: int = Field(..., ge=0, description="KSA-16")
    previous_invoice_hash: str = Field(..., min_length=1, description="KSA-13")
    tax_total_sar: Decimal | None = Field(None, description="BT-111, VAT total in SAR")
    supply_end_date: date | None = Field(None, description="KSA-24")
    issuance_reason: str | None = Field(None, description="KSA-10, on 381 and 383")
    prepayments: list[Prepayment] = Field(default_factory=list)
    seller: ZatcaParty
    buyer: ZatcaParty | None = None  # type: ignore[assignment]

    @property
    def mode(self) -> Literal["clearance", "reporting"]:
        """Standard documents (01) are cleared, simplified documents (02) are reported."""
        return "clearance" if self.transaction_code.startswith("01") else "reporting"
