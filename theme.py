"""
theme.py - Apariencia de la aplicacion: colores, hoja de estilos e iconos.
"""

from PyQt6.QtCore import QByteArray, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPalette, QPixmap
from PyQt6.QtSvg import QSvgRenderer

# Colores tomados del icono de la aplicacion (azul marino, verde y ambar)
C = {
    "bg":            "#e9eef5",   # fondo de la ventana
    "surface":       "#ffffff",   # paneles
    "surface_alt":   "#f4f7fb",   # encabezados de tabla, botones neutros
    "border":        "#d3dce8",
    "border_strong": "#8393a9",   # borde de campos de texto
    "ink":           "#14233a",   # texto principal
    "ink_soft":      "#54657d",   # texto secundario
    "navy":          "#0b3266",   # barra superior
    "navy_soft":     "#a9c4e6",   # texto secundario sobre la barra
    "blue":          "#0a5cad",   # accion / foco
    "blue_hover":    "#084b8e",
    "blue_tint":     "#d9e8f8",   # fila seleccionada con foco
    "idle_tint":     "#eaeff5",   # fila seleccionada sin foco
    "green":         "#1b7a3d",   # cobrar / exito
    "green_hover":   "#146131",
    "red":           "#b8322a",   # eliminar / error
    "red_tint":      "#fbe9e7",
    "amber":         "#935300",   # descuentos / stock bajo
}

FONT_FAMILIES = ["Segoe UI", "Inter", "Noto Sans", "sans-serif"]


def font(pixels, bold=False):
    f = QFont()
    f.setFamilies(FONT_FAMILIES)
    f.setPixelSize(pixels)
    if bold:
        f.setWeight(QFont.Weight.DemiBold)
    return f


# ── Iconos (trazos SVG de 24x24) ─────────────────────────────────────────────
_ICONS = {
    "search":   '<circle cx="11" cy="11" r="7"/><path d="M20.5 20.5 16 16"/>',
    "keyboard": '<rect x="2.5" y="6" width="19" height="12" rx="2"/>'
                '<path d="M6.5 10h.01M10 10h.01M14 10h.01M17.5 10h.01M8 14h8"/>',
    "settings": '<path d="M4 7h9M19 7h1M4 17h1M11 17h9"/>'
                '<circle cx="16" cy="7" r="2.6"/><circle cx="8" cy="17" r="2.6"/>',
    "cart":     '<path d="M2.5 4H5l2.4 11h10.4l2.2-8H6"/>'
                '<circle cx="9" cy="19.2" r="1.3"/><circle cx="16.5" cy="19.2" r="1.3"/>',
    "plus":     '<path d="M12 5v14M5 12h14"/>',
    "minus":    '<path d="M5 12h14"/>',
    "edit":     '<path d="M4 20l1-4.5L16 4.5l3.5 3.5L8.5 19z"/><path d="M13.5 7l3.5 3.5"/>',
    "trash":    '<path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 13h9l1-13M10.5 11v5M13.5 11v5"/>',
    "download": '<path d="M12 4v11M7.5 11l4.5 4.5 4.5-4.5M5 20h14"/>',
    "check":    '<path d="M4.5 12.5l5 5 10-11"/>',
}


def icon_pixmap(name, color, size=20, ratio=2.0):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="1.8" stroke-linecap="round" '
        f'stroke-linejoin="round">{_ICONS[name]}</svg>'
    )
    pixmap = QPixmap(int(size * ratio), int(size * ratio))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(QByteArray(svg.encode())).render(
        painter, QRectF(0, 0, pixmap.width(), pixmap.height())
    )
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def set_icon(button, name, color):
    button.setIcon(icon(name, color))
    if button.text():
        # Los estilos de Qt no permiten separar el icono del texto
        button.setText(f" {button.text()}")


def icon(name, color):
    result = QIcon(icon_pixmap(name, color))
    result.addPixmap(icon_pixmap(name, "#a3afbf"), QIcon.Mode.Disabled)
    return result


# ── Hoja de estilos ──────────────────────────────────────────────────────────
STYLESHEET = """
QMainWindow, QDialog, QMessageBox { background: %(bg)s; }
QLabel { color: %(ink)s; background: transparent; }
QLabel[role="soft"] { color: %(ink_soft)s; }
QLabel[role="error"] { color: %(red)s; }
QLabel[role="success"] { color: %(green)s; }
QToolTip { color: %(ink)s; background: %(surface)s; border: 1px solid %(border)s; padding: 4px; }

/* Barra superior */
#topBar { background: %(navy)s; }
#topBar QLabel { color: #ffffff; }
#topBar QLabel[role="soft"] { color: %(navy_soft)s; }
#topBar QPushButton {
    color: #ffffff; background: transparent; border: 1px solid #47699a;
}
#topBar QPushButton:hover { background: #17447f; }
#topBar QPushButton:focus { border: 2px solid #ffffff; }
#topBar #updateButton { background: %(green)s; border-color: %(green)s; font-weight: 600; }
#topBar #updateButton:hover { background: %(green_hover)s; }
#topBar #updateButton:focus { border: 2px solid #ffffff; }
#searchField {
    font-size: 17px; min-height: 44px; padding: 0 12px 0 4px;
    border: 2px solid transparent; border-radius: 8px;
}
#searchField:focus { border: 2px solid #5db4f5; }

/* Paneles */
#panel { background: %(surface)s; border: 1px solid %(border)s; border-radius: 10px; }
#totalBox { border-top: 1px solid %(border)s; }

/* Botones */
QPushButton {
    color: %(ink)s; background: %(surface)s;
    border: 1px solid %(border_strong)s; border-radius: 7px;
    min-height: 38px; padding: 0 14px;
}
QPushButton:hover { background: %(surface_alt)s; border-color: %(blue)s; }
QPushButton:pressed { background: %(idle_tint)s; }
QPushButton:focus { border: 2px solid %(blue)s; }
QPushButton:disabled { color: #8a97a8; background: %(surface)s; border-color: %(border)s; }
QPushButton[kind="primary"] {
    color: #ffffff; background: %(blue)s; border-color: %(blue)s; font-weight: 600;
}
QPushButton[kind="primary"]:hover { background: %(blue_hover)s; }
QPushButton[kind="primary"]:focus { border: 2px solid %(ink)s; }
QPushButton[kind="danger"] { color: %(red)s; }
QPushButton[kind="danger"]:hover { background: %(red_tint)s; border-color: %(red)s; }
QPushButton[kind="danger"]:disabled { color: #8a97a8; }
#checkoutButton {
    color: #ffffff; background: %(green)s; border: none; border-radius: 8px;
    min-height: 56px; font-size: 18px; font-weight: 600;
}
#checkoutButton:hover { background: %(green_hover)s; }
#checkoutButton:focus { border: 2px solid %(ink)s; }
#checkoutButton:disabled { color: #6d7b8e; background: #dbe2eb; }

/* Selector de carritos */
#cartTab {
    text-align: left; border: 1px solid %(border)s; border-radius: 8px;
    min-height: 54px; padding: 0; background: %(surface)s;
}
#cartTab:hover { background: %(surface_alt)s; border-color: %(blue)s; }
#cartTab:focus { border: 2px solid %(blue)s; }
#cartTab:checked { background: %(navy)s; border-color: %(navy)s; }
#cartTab QLabel[role="on"] { color: #ffffff; }
#cartTab QLabel[role="onSoft"] { color: %(navy_soft)s; }

/* Tablas */
QTableWidget { background: %(surface)s; border: none; outline: none; }
QHeaderView { background: %(surface_alt)s; border: none; }
QHeaderView::section {
    color: %(ink_soft)s; background: %(surface_alt)s; font-size: 12px; font-weight: 600;
    border: none; border-top: 1px solid %(border)s; border-bottom: 1px solid %(border)s;
    padding: 7px 12px;
}
QScrollBar:vertical { background: transparent; width: 12px; margin: 0; }
QScrollBar::handle:vertical {
    background: #b4c0cf; border-radius: 4px; min-height: 36px; margin: 2px;
}
QScrollBar::handle:vertical:hover { background: %(border_strong)s; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

/* Campos */
QLineEdit, QComboBox {
    color: %(ink)s; background: %(surface)s;
    border: 1px solid %(border_strong)s; border-radius: 7px;
    min-height: 36px; padding: 0 10px;
    selection-background-color: %(blue)s; selection-color: #ffffff;
}
QLineEdit:focus, QComboBox:focus { border: 2px solid %(blue)s; }
QLineEdit[big="true"] { font-size: 22px; min-height: 48px; }
QComboBox::drop-down { border: none; width: 28px; }
QComboBox QAbstractItemView {
    color: %(ink)s; background: %(surface)s; border: 1px solid %(border_strong)s;
    selection-background-color: %(blue_tint)s; selection-color: %(ink)s; outline: none;
}
QProgressBar {
    background: %(surface)s; border: 1px solid %(border_strong)s; border-radius: 7px;
    min-height: 14px; max-height: 14px;
}
QProgressBar::chunk { background: %(blue)s; border-radius: 6px; }
#keycap {
    color: %(ink)s; background: %(surface_alt)s; border: 1px solid %(border)s;
    border-bottom: 2px solid %(border_strong)s; border-radius: 5px; padding: 3px 8px;
    font-weight: 600;
}
""" % C


def apply_theme(app):
    app.setStyle("Fusion")
    app.setFont(font(14))
    # Paleta fija: sin ella, el modo oscuro de Windows se mezcla con estos colores
    palette = QPalette()
    roles = QPalette.ColorRole
    for role, color in (
        (roles.Window, "bg"), (roles.WindowText, "ink"),
        (roles.Base, "surface"), (roles.AlternateBase, "surface_alt"),
        (roles.Text, "ink"), (roles.Button, "surface"), (roles.ButtonText, "ink"),
        (roles.ToolTipBase, "surface"), (roles.ToolTipText, "ink"),
        (roles.PlaceholderText, "ink_soft"), (roles.Highlight, "blue"),
        (roles.HighlightedText, "surface"),
    ):
        palette.setColor(role, QColor(C[color]))
    app.setPalette(palette)
    app.setStyleSheet(STYLESHEET)
