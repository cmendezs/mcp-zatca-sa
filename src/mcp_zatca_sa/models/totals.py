"""Fill in the invoice amounts a caller leaves out (XML standard, chapters 9 and 10)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any


def round2(value: Decimal) -> Decimal:
    """Round half up to two decimals."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _dec(value: Any, default: str = "0") -> Decimal:
    return Decimal(str(default if value is None else value))


_AMOUNTS = (
    "sum_of_line_net_amounts",
    "allowances_total",
    "charges_total",
    "tax_exclusive_amount",
    "tax_total",
    "tax_total_sar",
    "tax_total_in_accounting_currency",
    "tax_inclusive_amount",
    "prepaid_amount",
    "rounding_amount",
    "amount_due",
)
_ALLOWANCE = ("amount", "base_amount", "tax_rate")


def _too_precise(value: Any) -> bool:
    """Whether writing *value* with two decimals would change it."""
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return False  # not a number: model validation reports it
    if not number.is_finite():
        return False
    _, digits, exponent = number.as_tuple()
    return int(exponent) < -2 and any(digits[int(exponent) + 2 :])


def _items(data: dict[str, Any], name: str, path: str = "") -> list[tuple[str, dict[str, Any]]]:
    items = data.get(name) or []
    if not isinstance(items, list | tuple):
        return []
    return [(f"{path}{name}[{i}].", x) for i, x in enumerate(items) if isinstance(x, dict)]


def check_decimals(data: dict[str, Any]) -> None:
    """Refuse amounts and VAT rates with more than two decimals.

    ZATCA writes both with two decimals (XML standard 7.3, BR-KSA-DEC-02), so a
    longer value would be rounded without notice. Unit prices and quantities are
    not restricted.

    Raises:
        ValueError: Naming every field that has more than two decimals.
    """
    groups: list[tuple[str, dict[str, Any], tuple[str, ...]]] = [("", data, _AMOUNTS)]
    for path, line in _items(data, "line_items"):
        groups.append((path, line, ("line_net_amount", "tax_rate")))
        groups += [(p, x, _ALLOWANCE) for p, x in _items(line, "line_allowances", path)]
    groups += [(p, x, _ALLOWANCE) for p, x in _items(data, "allowances_charges")]
    groups += [
        (p, x, ("taxable_amount", "tax_amount", "rate")) for p, x in _items(data, "tax_lines")
    ]
    groups += [
        (p, x, ("taxable_amount", "tax_amount", "tax_rate")) for p, x in _items(data, "prepayments")
    ]
    wrong = [
        f"{path}{name} ({values[name]})"
        for path, values, names in groups
        for name in names
        if values.get(name) is not None and _too_precise(values[name])
    ]
    if wrong:
        raise ValueError(f"More than 2 decimals: {', '.join(wrong)}. Round these values.")


def complete_totals(data: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of *data* with line amounts, VAT breakdown and totals filled in.

    Values the caller gives are kept. VAT rates are always the caller's input.

    Raises:
        ValueError: An amount or VAT rate has more than two decimals.
    """
    check_decimals(data)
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
    if exemptions:
        if data.get("tax_lines"):
            raise ValueError("exemptions is not used with tax_lines: put the codes in tax_lines.")
        unused = sorted(set(exemptions) - {category for category, _ in groups})
        if unused:
            raise ValueError(
                f"exemptions.{', exemptions.'.join(unused)}: no line, allowance or charge "
                "has this category."
            )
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
