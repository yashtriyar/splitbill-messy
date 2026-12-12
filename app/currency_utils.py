from decimal import Decimal, InvalidOperation


def to_money(value):
    """Parse a positive rupee amount with no more than two decimal places."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError("amount")
    raw = str(value).strip()
    if raw.startswith("Rs"):
        raw = raw[2:].strip()
    elif raw.startswith("₹"):
        raw = raw[1:].strip()
    try:
        amount = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError("amount") from exc
    if not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent < -2:
        raise ValueError("amount")
    try:
        return amount.quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ValueError("amount") from exc


def to_float(value):
    return float(to_money(value))


def round_rupees(value):
    return float(to_money(value))


def as_money(value):
    return f"{Decimal(str(value)).quantize(Decimal('0.01')):.2f}"
