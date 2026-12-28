from datetime import datetime
import importlib

try:
    import usb.core
    import usb.util
except Exception:  # pragma: no cover - optional when USB printing is not available
    usb = None

try:
    import win32print
except Exception:  # pragma: no cover - optional on non-Windows
    win32print = None


def _load_usb_backend():
    """Intenta cargar pyusb en runtime si no quedó cargado al importar el módulo."""
    global usb
    if usb is not None:
        return True
    try:
        usb = importlib.import_module("usb")
        importlib.import_module("usb.core")
        importlib.import_module("usb.util")
        return True
    except Exception:
        return False


def _load_win32_backend():
    """Intenta cargar win32print en runtime si no quedó cargado al importar el módulo."""
    global win32print
    if win32print is not None:
        return True
    try:
        win32print = importlib.import_module("win32print")
        return True
    except Exception:
        return False


# Base de datos de impresoras térmicas conocidas (Vendor ID, Product ID)
KNOWN_THERMAL_PRINTERS = {
    (0x04b8, 0x0202): "Epson TM-T20",
    (0x04b8, 0x0203): "Epson TM-T20II",
    (0x04b8, 0x0040): "Epson TM-U220",
    (0x0519, 0x0011): "Star Micronics TSP100",
    (0x0519, 0x0001): "Star Micronics TSP700",
    (0x065a, 0x0003): "Zebra LP2844",
    (0x04b8, 0x0302): "Epson TM-T82",
    (0x04b8, 0x0305): "Epson TM-T88II",
    (0x04b8, 0x0322): "Epson TM-T88III",
    (0x04b8, 0x0323): "Epson TM-T88IV",
    (0x04b8, 0x0324): "Epson TM-T88V",
}


def detect_thermal_printers():
    """
    Detecta impresoras térmicas USB disponibles en el sistema.

    Returns:
        list: Lista de tuplas (vendor_id, product_id, nombre, descripcion)
              Ejemplo: [(0x04b8, 0x0202, "Epson TM-T20", "Puerto: USB-1")]
    """
    printers = []

    if not _load_usb_backend():
        return []

    # Buscar todos los dispositivos USB
    try:
        devices = usb.core.find(find_all=True)
    except usb.core.NoBackendError:
        return []

    for device in devices:
        vendor_id = device.idVendor
        product_id = device.idProduct
        key = (vendor_id, product_id)

        # Verificar si es una impresora térmica conocida
        if key in KNOWN_THERMAL_PRINTERS:
            name = KNOWN_THERMAL_PRINTERS[key]

            # Intentar obtener descripción del dispositivo
            try:
                if device.manufacturer:
                    desc = device.manufacturer
                else:
                    desc = f"Vendor: 0x{vendor_id:04x}, Product: 0x{product_id:04x}"
            except Exception:
                desc = f"Vendor: 0x{vendor_id:04x}, Product: 0x{product_id:04x}"

            printers.append((vendor_id, product_id, name, desc))

    return printers


def detect_windows_printers():
    """
    Detecta impresoras instaladas en Windows via spooler.

    Returns:
        list: Lista de nombres de impresoras.
    """
    if not _load_win32_backend():
        return []

    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    printers = []
    try:
        for info in win32print.EnumPrinters(flags):
            name = info[2]
            if name:
                printers.append(name)
    except Exception:
        return []

    return printers


CURRENCY_SYMBOL = "$"


def format_chilean_number(value):
    """
    Convierte un número a formato chileno.
    - Sin decimales
    - Centenas separadas por punto (.)
    Ej: 1234567 -> 1.234.567
    """
    # Convertir a entero (sin decimales)
    integer_value = int(round(value))
    # Usar format con separador de miles en punto
    return f"{CURRENCY_SYMBOL}{integer_value:,.0f}".replace(",", ".")


def print_ticket(empresa, caja, order_name, items, total,
                 printer_vendor_id="0x04b8", printer_product_id="0x0202",
                 printer_mode="usb", printer_name=""):
    """
    Imprime ticket térmico de 80mm vía ESC/POS.
    Formato:
    - Título: "TICKET DE VENTA"
    - Nombre empresa
    - Fecha y hora actual
    - Tabla: producto, cantidad, PXQ
    - Total alineado a la derecha

    Args:
        empresa: Nombre de la empresa
        caja: Identificador de la caja
        order_name: Número de pedido
        items: Lista de items del carrito
        total: Total de la compra
        printer_vendor_id: Vendor ID de la impresora (hex string o int)
        printer_product_id: Product ID de la impresora (hex string o int)

    Si falla, lanza excepción.
    """
    from escpos.printer import Usb, Win32Raw

    if printer_mode != "win32" and not _load_usb_backend():
        raise RuntimeError(
            "No se encontro el modulo 'usb' (pyusb). "
            "Instala dependencias y recompila la aplicacion."
        )

    if printer_mode == "win32" and not _load_win32_backend():
        raise RuntimeError(
            "No se encontro el modulo 'win32print' (pywin32). "
            "Instala dependencias y recompila la aplicacion."
        )

    # Crear conexión con impresora
    if printer_mode == "win32" and printer_name:
        p = Win32Raw(printer_name)
    else:
        # Convertir vendor/product IDs de string hex a int si es necesario
        try:
            if isinstance(printer_vendor_id, str) and printer_vendor_id:
                vendor_id = int(printer_vendor_id, 16)
            else:
                vendor_id = printer_vendor_id

            if isinstance(printer_product_id, str) and printer_product_id:
                product_id = int(printer_product_id, 16)
            else:
                product_id = printer_product_id
        except ValueError as exc:
            raise ValueError("IDs USB invalidos. Usa formato 0xFFFF") from exc

        p = Usb(vendor_id, product_id)

    # Forzar juego de caracteres USA y codepage para evitar yen en lugar de $
    try:
        p._raw(b"\x1b\x52\x00")  # ESC R 0 (USA)
    except Exception:
        pass

    try:
        p.charcode("CP437")
    except Exception:
        try:
            p._raw(b"\x1b\x74\x00")  # ESC t 0 (CP437)
        except Exception:
            try:
                p._raw(b"\x1b\x74\x13")  # ESC t 19 (CP858)
            except Exception:
                pass

    try:
        # ── ENCABEZADO ──────────────────────────────────────────────────────
        p.set(align="center", bold=True, width=2, height=2)
        p.text("TICKET DE VENTA\n")

        p.set(align="center", bold=True, width=1, height=1)
        p.text(f"{empresa}\n")

        # Fecha y hora actual
        p.set(align="center", bold=False, width=1, height=1)
        now = datetime.now()
        fecha = now.strftime("%d/%m/%Y")
        hora = now.strftime("%H:%M:%S")
        p.text(f"{fecha} {hora}\n")

        line_width = 42

        # Línea separadora
        p.set(align="center")
        p.text("=" * line_width + "\n")

        # ── DATOS DEL PEDIDO ────────────────────────────────────────────────
        p.set(align="left", bold=False, width=1, height=1)
        p.text(f"Caja: {caja}\n")
        p.text(f"Pedido: {order_name}\n")

        # Línea separadora
        p.text("-" * line_width + "\n")

        # ── ENCABEZADO DE TABLA ─────────────────────────────────────────────
        p.set(align="left", bold=True, width=1, height=1)
        # Ajustado para ancho de 80mm (~42 caracteres)
        header = f"{'PRODUCTO':<20}  {'CAN':>4}  {'SUBTOTAL':>14}"
        p.text(header + "\n")
        p.text("-" * line_width + "\n")

        # ── ITEMS DEL CARRITO ───────────────────────────────────────────────
        p.set(align="left", bold=False, width=1, height=1)
        for item in items:
            subtotal = item["qty"] * item["price_unit"]

            # Nombre del producto (máximo 20 caracteres para espacio)
            product_name = item["name"][:20].ljust(20)
            qty_str = str(item["qty"]).rjust(4)

            # Precio por cantidad en formato chileno
            pxq_str = format_chilean_number(subtotal).rjust(14)

            # Primera línea: producto, cantidad, subtotal
            p.text(f"{product_name}  {qty_str}  {pxq_str}\n")

            # Línea de descuento si el precio fue modificado
            list_price = item.get("list_price", item["price_unit"])
            if list_price > 0 and item["price_unit"] < list_price:
                discount_pct = round((1 - item["price_unit"] / list_price) * 100)
                ahorro = (list_price - item["price_unit"]) * item["qty"]
                orig_str = format_chilean_number(list_price)
                ahorro_str = format_chilean_number(ahorro)
                p.text(f"  * Desc.{discount_pct}% (P.orig:{orig_str})\n")
                p.text(f"    Ahorro: {ahorro_str}\n")

        # ── SEPARADOR Y TOTAL ───────────────────────────────────────────────
        p.text("-" * line_width + "\n")

        # Total en formato chileno, con label y valor separados
        total_formatted = format_chilean_number(total)
        p.set(align="left", bold=True, width=2, height=2)
        # Construir línea de total con espacios entre label y valor
        total_line = f"{'TOTAL':<10}{total_formatted:>{line_width - 10}}\n"
        p.text(total_line)

        # Espacio en blanco
        p.set(align="center", bold=False, width=1, height=1)
        p.text("\n")
        p.text("Gracias por su compra\n")
        p.text("\n")

        # Cortar papel
        p.cut()

    finally:
        # Cerrar conexión siempre
        p.close()
