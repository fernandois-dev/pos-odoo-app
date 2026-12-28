"""
dialogs.py - Ventanas de dialogo del POS: avisos, edicion, atajos y configuracion.
"""

import threading

from PyQt6.QtCore import QEventLoop, QObject, QPointF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

from formatting import format_price_cl, format_qty, parse_price, parse_qty
from odoo_client import OdooClient
from printer import detect_thermal_printers, detect_windows_printers
from theme import C, font
from updater import UpdateCancelled, UpdateError, download_update, install_and_restart


# ── Avisos ───────────────────────────────────────────────────────────────────
def _message(parent, icon, title, text):
    box = QMessageBox(icon, title, text, parent=parent)
    # Los mensajes de error de Odoo pueden traer HTML
    box.setTextFormat(Qt.TextFormat.PlainText)
    return box


def show_info(parent, title, text):
    box = _message(parent, QMessageBox.Icon.Information, title, text)
    box.addButton("Aceptar", QMessageBox.ButtonRole.AcceptRole)
    box.exec()


def show_warning(parent, title, text):
    box = _message(parent, QMessageBox.Icon.Warning, title, text)
    box.addButton("Aceptar", QMessageBox.ButtonRole.AcceptRole)
    box.exec()


def show_error(parent, title, text):
    box = _message(parent, QMessageBox.Icon.Critical, title, text)
    box.addButton("Aceptar", QMessageBox.ButtonRole.AcceptRole)
    box.exec()


def ask_confirm(parent, title, text, action):
    box = _message(parent, QMessageBox.Icon.Question, title, text)
    yes = box.addButton(action, QMessageBox.ButtonRole.AcceptRole)
    cancel = box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(cancel)
    box.setEscapeButton(cancel)
    box.exec()
    return box.clickedButton() is yes


# ── Piezas comunes ───────────────────────────────────────────────────────────
def make_button(text, kind=None, on_click=None):
    button = QPushButton(text)
    if kind:
        button.setProperty("kind", kind)
    if on_click:
        button.clicked.connect(lambda _checked=False: on_click())
    return button


def _button_row(dialog, accept_text, on_accept):
    row = QHBoxLayout()
    row.setSpacing(10)
    row.addStretch()
    cancel = make_button("Cancelar", on_click=dialog.reject)
    cancel.setAutoDefault(False)
    accept = make_button(accept_text, "primary", on_accept)
    accept.setDefault(True)
    row.addWidget(cancel)
    row.addWidget(accept)
    return row


def set_role(label, role):
    """Cambia el color de una etiqueta segun los roles definidos en theme.py."""
    label.setProperty("role", role)
    label.style().unpolish(label)
    label.style().polish(label)


class ComboBox(QComboBox):
    """QComboBox con flecha dibujada: al aplicar estilos, Qt quita la original."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(C["ink_soft"]), 1.8))
        x, y = self.width() - 18, self.height() / 2
        painter.drawPolyline(
            [QPointF(x - 5, y - 2.5), QPointF(x, y + 2.5), QPointF(x + 5, y - 2.5)]
        )
        painter.end()

    def wheelEvent(self, event):
        # Evita cambiar de impresora al desplazar el formulario con la rueda
        event.ignore()


# ── Edicion de cantidad y precio ─────────────────────────────────────────────
class ItemDialog(QDialog):
    """Pide el precio y, si se entrega `qty`, tambien la cantidad."""

    def __init__(self, parent, name, price, qty=None, list_price=None,
                 accept_text="Guardar"):
        super().__init__(parent)
        self.setWindowTitle("Editar producto" if qty is not None else "Editar precio")
        self.setMinimumWidth(400)
        self._original_price = price
        self.price = price
        self.qty = qty

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(6)

        title = QLabel(name)
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setFont(font(18, bold=True))
        title.setWordWrap(True)
        layout.addWidget(title)

        if list_price is not None:
            hint = QLabel(f"Precio de lista: {format_price_cl(list_price)}")
            hint.setProperty("role", "soft")
            layout.addWidget(hint)
        layout.addSpacing(10)

        self.qty_edit = None
        if qty is not None:
            self.qty_edit = self._add_field(layout, "Cantidad", format_qty(qty))
        self.price_edit = self._add_field(layout, "Precio unitario", str(int(price)))

        self.error_label = QLabel("")
        self.error_label.setProperty("role", "error")
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)
        layout.addLayout(_button_row(self, accept_text, self._confirm))

        first = self.qty_edit or self.price_edit
        first.setFocus()
        first.selectAll()

    @staticmethod
    def _add_field(layout, label_text, value):
        edit = QLineEdit(value)
        edit.setProperty("big", True)
        label = QLabel(label_text)
        label.setBuddy(edit)
        layout.addWidget(label)
        layout.addWidget(edit)
        layout.addSpacing(8)
        return edit

    def _fail(self, edit, text):
        self.error_label.setText(text)
        edit.setFocus()
        edit.selectAll()

    def _confirm(self):
        if self.qty_edit is not None:
            text = self.qty_edit.text().strip()
            if text.isdigit() and len(text) >= 8:
                # Se escaneo otro producto con esta ventana abierta
                self._fail(self.qty_edit,
                           "Eso parece un código de barras. Ingresa la cantidad.")
                return
            try:
                qty = round(parse_qty(text), 2)
            except ValueError:
                self._fail(self.qty_edit, "Ingresa un número válido, por ejemplo 1 o 2,25.")
                return
            if qty <= 0:
                self._fail(self.qty_edit, "La cantidad debe ser mayor a 0.")
                return
            self.qty = qty

        # El campo muestra el precio sin decimales: si no se toco, se conserva exacto
        if self.price_edit.isModified():
            try:
                price = parse_price(self.price_edit.text())
            except ValueError:
                self._fail(self.price_edit, "Ingresa un precio válido, por ejemplo 1500.")
                return
        else:
            price = self._original_price
        if price <= 0:
            self._fail(self.price_edit, "El precio debe ser mayor a 0.")
            return
        self.price = price
        self.accept()


# ── Atajos de teclado ────────────────────────────────────────────────────────
class HotkeysDialog(QDialog):
    HOTKEYS = [
        ("Navegación", [
            ("F1", "Alternar entre la búsqueda y el carrito"),
            ("F7", "Cambiar al carrito 1"),
            ("F8", "Cambiar al carrito 2"),
            ("F9", "Cambiar al carrito 3"),
        ]),
        ("Productos", [
            ("Enter", "Agregar el producto al carrito"),
            ("Enter otra vez", "Editar el producto recién agregado"),
        ]),
        ("Carrito", [
            ("Enter", "Editar cantidad o precio del producto"),
            ("F5", "Eliminar el producto seleccionado"),
            ("Ctrl + Enter", "Crear presupuesto e imprimir ticket"),
        ]),
    ]

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Atajos de teclado")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(9)
        grid.setColumnStretch(1, 1)
        row = 0
        for title, keys in self.HOTKEYS:
            heading = QLabel(title)
            heading.setFont(font(16, bold=True))
            if row:
                heading.setContentsMargins(0, 12, 0, 0)
            grid.addWidget(heading, row, 0, 1, 2)
            row += 1
            for key, description in keys:
                cap = QLabel(key)
                cap.setObjectName("keycap")
                grid.addWidget(cap, row, 0, Qt.AlignmentFlag.AlignLeft)
                grid.addWidget(QLabel(description), row, 1)
                row += 1
        layout.addLayout(grid)

        note = QLabel("En las listas también puedes usar doble clic en lugar de Enter.")
        note.setProperty("role", "soft")
        note.setContentsMargins(0, 10, 0, 8)
        layout.addWidget(note)
        layout.addWidget(make_button("Cerrar", on_click=self.accept))


# ── Actualizacion ────────────────────────────────────────────────────────────
class BackgroundTask(QObject):
    """Ejecuta `work` en otro hilo y avisa en el de la interfaz con `done`."""

    done = pyqtSignal(object, object)  # (resultado, error)
    progress = pyqtSignal(int)

    def start(self, work):
        def run():
            result = error = None
            try:
                result = work()
            except Exception as e:
                error = e
            try:
                self.done.emit(result, error)
            except RuntimeError:
                pass  # la app se cerro mientras tanto
        threading.Thread(target=run, daemon=True).start()


class UpdateDialog(QDialog):
    """Descarga e instala una version. Si se acepta, la nueva ya se esta abriendo."""

    def __init__(self, parent, update):
        super().__init__(parent)
        self.setWindowTitle("Actualizar POS")
        self.setMinimumWidth(420)
        self._cancelled = threading.Event()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)
        title = QLabel(f"Descargando la versión {update['version']}")
        title.setFont(font(18, bold=True))
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        note = QLabel("El POS se reiniciará solo al terminar.")
        note.setProperty("role", "soft")
        for widget in (title, self.bar, note):
            layout.addWidget(widget)
        layout.addWidget(make_button("Cancelar", on_click=self.reject),
                         alignment=Qt.AlignmentFlag.AlignRight)

        self._task = BackgroundTask(self)
        self._task.progress.connect(self.bar.setValue)
        self._task.done.connect(self._on_downloaded)
        self._task.start(lambda: download_update(
            update, on_progress=self._task.progress.emit,
            is_cancelled=self._cancelled.is_set))

    def reject(self):
        self._cancelled.set()
        super().reject()

    def _on_downloaded(self, new_exe, error):
        if self._cancelled.is_set() or isinstance(error, UpdateCancelled):
            return
        if error is None:
            try:
                install_and_restart(new_exe)
            except UpdateError as e:
                error = e
        if error is None:
            self.accept()
            return
        text = str(error) if isinstance(error, UpdateError) else (
            f"No se pudo descargar la actualización. Revisa la conexión a internet.\n{error}")
        show_error(self, "Actualizar POS", text)
        super().reject()


# ── Configuracion ────────────────────────────────────────────────────────────
class SettingsDialog(QDialog):
    """Al aceptar, deja la configuracion en `new_config` y la conexion en `odoo`."""

    ODOO_FIELDS = [
        ("URL de Odoo", "odoo_url"),
        ("Base de datos", "odoo_db"),
        ("Usuario", "odoo_user"),
        ("Contraseña", "odoo_password"),
    ]
    CAJA_FIELDS = [
        ("Nombre de caja", "caja"),
        ("ID de cliente", "cliente_id"),
        ("Nombre de empresa", "empresa_nombre"),
    ]

    def __init__(self, parent, config):
        super().__init__(parent)
        self.setWindowTitle("Configuración")
        self._config = config
        self.new_config = None
        self.odoo = None
        self.edits = {}

        content = QWidget()
        sections = QVBoxLayout(content)
        sections.setContentsMargins(20, 18, 20, 18)
        sections.setSpacing(14)
        self._add_section(sections, "Conexión con Odoo", self.ODOO_FIELDS)
        self._add_section(sections, "Datos de la caja", self.CAJA_FIELDS)
        self._add_printer_section(sections)
        sections.addStretch()
        self.edits["odoo_password"].setEchoMode(QLineEdit.EchoMode.Password)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        footer = QVBoxLayout()
        footer.setContentsMargins(20, 10, 20, 16)
        footer.addWidget(self.status_label)
        footer.addLayout(_button_row(self, "Guardar y conectar", self._save))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(scroll, 1)
        layout.addLayout(footer)

        available = self.screen().availableGeometry().height()
        self.resize(600, min(800, available - 80))

    def _add_section(self, parent_layout, title, fields):
        panel = QFrame()
        panel.setObjectName("panel")
        form = QFormLayout(panel)
        form.setContentsMargins(18, 14, 18, 18)
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        heading = QLabel(title)
        heading.setFont(font(16, bold=True))
        form.addRow(heading)
        for label_text, key in fields:
            self.edits[key] = QLineEdit(str(self._config.get(key, "")))
            label = QLabel(label_text)
            label.setMinimumSize(140, 38)
            form.addRow(label, self.edits[key])
        parent_layout.addWidget(panel)
        return form

    def _add_printer_section(self, parent_layout):
        form = self._add_section(parent_layout, "Impresora térmica", [])
        self.printer_form = form
        self.printer_combo = ComboBox()
        # Un nombre largo no debe ensanchar el dialogo
        self.printer_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.printer_combo.setMinimumContentsLength(20)
        self.printer_combo.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        label = QLabel("Impresora")
        label.setMinimumSize(140, 38)
        form.addRow(label, self.printer_combo)

        for label_text, key in (("Vendor ID", "printer_vendor_id"),
                                ("Product ID", "printer_product_id")):
            self.edits[key] = QLineEdit(str(self._config.get(key, "")))
            self.edits[key].setPlaceholderText("0x04b8")
            label = QLabel(label_text)
            label.setMinimumSize(140, 38)
            form.addRow(label, self.edits[key])

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        for text, handler in (("Detectar impresoras", self._detect_printers),
                              ("Imprimir prueba", self._test_printer)):
            button = make_button(text, on_click=handler)
            button.setAutoDefault(False)
            buttons.addWidget(button)
        form.addRow(buttons)

        self.printer_combo.currentIndexChanged.connect(self._on_printer_changed)
        self._load_printers(self._config)

    # ── Impresoras ──
    def _load_printers(self, current):
        """Llena la lista y deja elegida la impresora de `current`. Retorna cuantas hay."""
        options = []  # (texto, modo, vendor_id, product_id, nombre); IDs None = manual
        for name in detect_windows_printers():
            options.append((f"Windows: {name}", "win32", "", "", name))
        for vendor_id, product_id, name, desc in detect_thermal_printers():
            options.append((f"USB: {name} ({desc})", "usb",
                            f"0x{vendor_id:04x}", f"0x{product_id:04x}", ""))
        found = len(options)

        mode = current.get("printer_mode", "usb")
        name = current.get("printer_name", "")
        ids = (current.get("printer_vendor_id"), current.get("printer_product_id"))
        selected = None
        for i, option in enumerate(options):
            if option[1] != mode:
                continue
            if (option[4] == name) if mode == "win32" else (option[2:4] == ids):
                selected = i
                break
        if selected is None and mode == "win32" and name:
            # Apagada o desconectada: se mantiene para no reemplazarla al guardar
            options.append((f"Windows: {name} (no detectada)", "win32", "", "", name))
            selected = len(options) - 1
        options.append(("USB: ingresar IDs a mano", "usb", None, None, ""))
        if selected is None:
            selected = len(options) - 1

        self.printer_combo.blockSignals(True)
        self.printer_combo.clear()
        for option in options:
            self.printer_combo.addItem(option[0], option[1:])
        self.printer_combo.setCurrentIndex(selected)
        self.printer_combo.blockSignals(False)
        self._on_printer_changed()
        return found

    def _on_printer_changed(self, _index=None):
        _mode, vendor_id, _product_id, _name = self.printer_combo.currentData()
        for key in ("printer_vendor_id", "printer_product_id"):
            self.printer_form.setRowVisible(self.edits[key], vendor_id is None)

    def _printer_config(self):
        mode, vendor_id, product_id, name = self.printer_combo.currentData()
        if vendor_id is None:
            vendor_id = self.edits["printer_vendor_id"].text().strip()
            product_id = self.edits["printer_product_id"].text().strip()
        return {
            "printer_mode": mode,
            "printer_vendor_id": vendor_id,
            "printer_product_id": product_id,
            "printer_name": name,
        }

    def _detect_printers(self):
        self._set_status("Detectando impresoras...")
        try:
            found = self._load_printers(self._printer_config())
        except Exception as e:
            self._set_status(f"Error al detectar: {e}", "error")
            return
        if found:
            self._set_status(f"Se encontraron {found} impresora(s).", "success")
        else:
            self._set_status("No se encontraron impresoras.", "error")

    def _test_printer(self):
        config = self._printer_config()
        if config["printer_mode"] != "win32":
            try:
                vendor_id = int(config["printer_vendor_id"], 16)
                product_id = int(config["printer_product_id"], 16)
            except ValueError:
                self._set_status(
                    "IDs USB inválidos. Usa el formato 0x04b8.", "error")
                return

        self._set_status("Probando impresora...")
        try:
            from escpos.printer import Usb, Win32Raw
            if config["printer_mode"] == "win32":
                printer = Win32Raw(config["printer_name"])
            else:
                printer = Usb(vendor_id, product_id)
            printer.set(align="center", bold=True, width=2, height=2)
            printer.text("PRUEBA OK\n")
            printer.set(width=1, height=1)
            printer.text("\n")
            printer.cut()
            printer.close()
        except Exception as e:
            self._set_status("Error de impresora.", "error")
            show_error(self, "Error de impresora", str(e))
            return
        self._set_status("Prueba enviada a la impresora.", "success")

    # ── Guardar ──
    def _set_status(self, text, role="soft"):
        self.status_label.setText(text)
        set_role(self.status_label, role)
        # Lo que sigue bloquea la interfaz: pintar el mensaje antes
        self.repaint()
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

    def _save(self):
        new_config = {key: edit.text().strip() for key, edit in self.edits.items()}
        new_config.update(self._printer_config())
        try:
            new_config["cliente_id"] = int(new_config["cliente_id"])
        except ValueError:
            new_config["cliente_id"] = 8

        credentials = [new_config[key] for _label, key in self.ODOO_FIELDS]
        if not all(credentials):
            self._set_status(
                "Faltan datos: completa URL, base de datos, usuario y contraseña.", "error")
            return

        self._set_status("Conectando...")
        try:
            self.odoo = OdooClient(*credentials)
        except Exception as e:
            self._set_status("No se pudo conectar con Odoo.", "error")
            show_error(self, "Error de conexión", str(e))
            return
        self.new_config = new_config
        self.accept()
