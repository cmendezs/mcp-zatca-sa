"""Saudi invoice model, on the EN 16931 invoice tree.

ZATCA XML Implementation Standard v1.2 (2023-05-19) is a KSA CIUS of EN 16931-1:2017.
This skeleton carries the header fields that have no EN 16931 term. KSA business rules
are not implemented yet, so a valid model says nothing about ZATCA compliance.
"""

from __future__ import annotations

from datetime import time
from typing import Literal

from mcp_einvoicing_core.en16931 import EN16931Invoice
from pydantic import Field

# KSA-2 structure NNPNESB (rule BR-KSA-06).
_TRANSACTION_CODE = r"^0[12][01]{5}$"


class ZatcaInvoice(EN16931Invoice):
    """EN 16931 invoice with the KSA header fields."""

    profile: str = Field("", description="BT-24. ZATCA defines no CustomizationID")
    business_process: str | None = Field("reporting:1.0", description="BT-23 (BR-KSA-EN16931-01)")
    uuid: str = Field(..., pattern=r"^[A-Za-z0-9-]+$", description="KSA-1 (BR-KSA-03)")
    issue_time: time = Field(..., description="KSA-25 (BR-KSA-70)")
    transaction_code: str = Field(..., pattern=_TRANSACTION_CODE, description="KSA-2")
    invoice_counter_value: int = Field(..., ge=0, description="KSA-16 (BR-KSA-33, -34)")
    previous_invoice_hash: str = Field(..., min_length=1, description="KSA-13 (BR-KSA-61)")

    @property
    def mode(self) -> Literal["clearance", "reporting"]:
        """Standard documents (01) are cleared, simplified documents (02) are reported."""
        return "clearance" if self.transaction_code.startswith("01") else "reporting"
