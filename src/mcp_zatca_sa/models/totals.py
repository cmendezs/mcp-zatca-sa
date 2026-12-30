"""Fill in the invoice amounts a caller leaves out (XML standard, chapters 9 and 10)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any


def round2(value: Decimal) -> Decimal:
    """Round half up to two decimals."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _dec(value: Any, default: str = "0") -> Decimal:
    return Decimal(str(default if value is None else value))


def complete_totals(data: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of *data* with line amounts, VAT breakdown and totals filled in.

    Values the caller gives are kept. VAT rates are always the caller's input.
    """
    data = dict(data)
    lines = [dict(line) for line in data.get("line_items", [])]
    for number, line in enumerate(lines, 1):
        line.setdefault("line_id", str(number))
        if line.get("line_net_amount") is None:
            gross = round2(
                _dec(line.get("quantity"))
                * _dec(line.get("unit_price"))
                / _dec(line.get("unit_price_base_quantity"), "1")
            )
            for extra in line.get("line_allowances", []):
                sign = 1 if extra.get("is_charge") else -1
                gross += sign * _dec(extra.get("amount"))
            line["line_net_amount"] = gross
    data["line_items"] = lines

    groups: dict[tuple[str, Decimal], Decimal] = {}
    totals = {True: Decimal("0"), False: Decimal("0")}
    for line in lines:
        key = (line.get("tax_category", "S"), _dec(line.get("tax_rate")))
        groups[key] = groups.get(key, Decimal("0")) + _dec(line["line_net_amount"])
    for item in data.get("allowances_charges", []):
        is_charge = bool(item.get("is_charge"))
        amount = _dec(item.get("amount"))
        totals[is_charge] += amount
        key = (item.get("tax_category", "S"), _dec(item.get("tax_rate")))
        groups[key] = groups.get(key, Decimal("0")) + (amount if is_charge else -amount)

    exemptions = data.pop("exemptions", {})
    if not data.get("tax_lines"):
        data["tax_lines"] = [
            {
                "category": category,
                "rate": rate,
                "taxable_amount": round2(taxable),
                "tax_amount": round2(taxable * rate / 100),
                "exemption_reason_code": exemptions.get(category, {}).get("code"),
                "exemption_reason": exemptions.get(category, {}).get("reason"),
            }
            for (category, rate), taxable in groups.items()
        ]

    def keep(name: str, value: Decimal) -> Decimal:
        if data.get(name) is None:
            data[name] = round2(value)
        return _dec(data[name])

    line_sum = sum((_dec(x["line_net_amount"]) for x in lines), Decimal())
    net = keep("sum_of_line_net_amounts", line_sum)
    allowances = keep("allowances_total", totals[False])
    charges = keep("charges_total", totals[True])
    exclusive = keep("tax_exclusive_amount", net - allowances + charges)
    tax = keep("tax_total", sum((_dec(t["tax_amount"]) for t in data["tax_lines"]), Decimal()))
    inclusive = keep("tax_inclusive_amount", exclusive + tax)
    advances = [
        _dec(p["taxable_amount"]) + _dec(p["tax_amount"]) for p in data.get("prepayments", [])
    ]
    prepaid = keep("prepaid_amount", sum(advances, Decimal()))
    keep("amount_due", inclusive - prepaid + _dec(data.get("rounding_amount")))
    return data
