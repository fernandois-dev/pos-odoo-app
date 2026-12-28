"""Formato y lectura de precios y cantidades (convencion chilena)."""

import re


def format_price_cl(price):
    """Convierte precio a formato chileno: $1.234 (sin decimales, con puntos)"""
    return f"${int(price):,}".replace(",", ".")


def format_qty(qty):
    """Formatea cantidad: enteros sin decimales, o hasta 2 decimales si los tiene"""
    if isinstance(qty, (int, float)):
        if qty == int(qty):
            return str(int(qty))
        return f"{qty:.2f}".rstrip("0").rstrip(".")
    return str(qty)


def parse_price(text):
    """
    Lee un precio escrito por el cajero. Lanza ValueError si no es valido.
    Los puntos seguidos de 3 digitos son separador de miles: "1.500" es 1500.
    """
    text = text.strip().lstrip("$").strip()
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", text):
        text = text.replace(".", "")
    return _to_number(text)


def parse_qty(text):
    """Lee una cantidad; acepta coma o punto decimal. Lanza ValueError si no es valida."""
    return _to_number(text.strip())


def _to_number(text):
    # float() aceptaria tambien "nan", "inf" o "1e5"
    text = text.replace(",", ".")
    if not re.fullmatch(r"\d+(\.\d*)?|\.\d+", text):
        raise ValueError(f"Numero invalido: {text!r}")
    return float(text)
