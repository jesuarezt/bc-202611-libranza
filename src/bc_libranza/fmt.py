"""Formatos numéricos en convención colombiana (punto de miles, coma decimal)."""


def _co(number: str) -> str:
    return number.replace(",", "§").replace(".", ",").replace("§", ".")


def integer(value: float) -> str:
    return _co(f"{value:,.0f}")


def pct(value: float, decimals: int = 1) -> str:
    return _co(f"{value * 100:,.{decimals}f}") + "%"


def cop(value: float) -> str:
    """Pesos con escala legible: billones, miles de millones (mil M) o millones (M)."""
    if abs(value) >= 1e12:
        return "$ " + _co(f"{value / 1e12:,.2f}") + " billones"
    if abs(value) >= 1e9:
        return "$ " + _co(f"{value / 1e9:,.1f}") + " mil M"
    if abs(value) >= 1e6:
        return "$ " + _co(f"{value / 1e6:,.1f}") + " M"
    return "$ " + integer(value)


_MONTHS = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


def month(period: str) -> str:
    """'2026-01' → 'enero de 2026'."""
    year, number = period.split("-")[:2]
    return f"{_MONTHS[int(number) - 1]} de {year}"
