"""
pos_app.py - Ventana principal del Punto de Venta (PyQt6).
"""

from PyQt6.QtCore import QEvent, QRect, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QFontMetrics, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QFrame, QGridLayout, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMainWindow, QPushButton, QStackedWidget, QStyle,
    QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from cart import Cart
from dialogs import (
    BackgroundTask, HotkeysDialog, ItemDialog, SettingsDialog, UpdateDialog, ask_confirm,
    make_button, set_role, show_error, show_info, show_warning,
)
from formatting import format_price_cl, format_qty
from printer import print_ticket
from theme import C, font, icon, icon_pixmap, set_icon
from updater import can_update, check_for_update, remove_old_version
from version import VERSION

# IDs de productos merma (permiten editar precio)
MERMA_IDS = {53956, 53957}

LOW_STOCK = 5

UPDATE_CHECK_MS = 2 * 60 * 60 * 1000  # las cajas pueden quedar abiertas todo el dia

# Datos extra de cada celda que usa RowDelegate
COLOR_ROLE = Qt.ItemDataRole.UserRole
DETAIL_ROLE = Qt.ItemDataRole.UserRole + 1
DETAIL_COLOR_ROLE = Qt.ItemDataRole.UserRole + 2
BOLD_ROLE = Qt.ItemDataRole.UserRole + 3

ALIGN_LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
ALIGN_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


class RowDelegate(QStyledItemDelegate):
    """Dibuja celdas con un texto principal y, opcionalmente, un detalle debajo."""

    ROW_HEIGHT = 54
    PADDING = 12

    def paint(self, painter, option, index):
        painter.save()
        rect = option.rect
        if option.state & QStyle.StateFlag.State_Selected:
            focused = option.widget is not None and option.widget.hasFocus()
            painter.fillRect(rect, QColor(C["blue_tint" if focused else "idle_tint"]))
            if index.column() == 0:
                mark = QColor(C["blue" if focused else "border_strong"])
                painter.fillRect(QRect(rect.left(), rect.top(), 4, rect.height()), mark)
        painter.setPen(QColor(C["border"]))
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())

        area = rect.adjusted(self.PADDING, 0, -self.PADDING, 0)
        align = index.data(Qt.ItemDataRole.TextAlignmentRole) or ALIGN_LEFT
        main_font = font(15, bold=bool(index.data(BOLD_ROLE)))
        detail = index.data(DETAIL_ROLE)
        if detail:
            main_area = QRect(area.left(), area.top() + 7, area.width(), 22)
            detail_area = QRect(area.left(), area.top() + 29, area.width(), 18)
            self._text(painter, detail_area, align, detail, font(12),
                       index.data(DETAIL_COLOR_ROLE) or C["ink_soft"])
        else:
            main_area = area.adjusted(0, 4, 0, -4)
        self._text(painter, main_area, align, index.data() or "", main_font,
                   index.data(COLOR_ROLE) or C["ink"], two_lines=not detail)
        painter.restore()

    @staticmethod
    def _text(painter, rect, align, text, text_font, color, two_lines=False):
        metrics = QFontMetrics(text_font)
        lines = [text]
        if two_lines and metrics.horizontalAdvance(text) > rect.width():
            # Primera linea: todas las palabras que quepan
            first, _, rest = text.partition(" ")
            while rest:
                word, _, tail = rest.partition(" ")
                if metrics.horizontalAdvance(f"{first} {word}") > rect.width():
                    break
                first, rest = f"{first} {word}", tail
            lines = [first, rest] if rest else [first]
        painter.setFont(text_font)
        painter.setPen(QColor(color))
        height = 20 if len(lines) > 1 else rect.height()
        top = rect.top() + (rect.height() - height * len(lines)) // 2
        for i, line in enumerate(lines):
            line_rect = QRect(rect.left(), top + i * height, rect.width(), height)
            painter.drawText(line_rect, align, metrics.elidedText(
                line, Qt.TextElideMode.ElideRight, rect.width()))

    def sizeHint(self, option, index):
        return QSize(super().sizeHint(option, index).width(), self.ROW_HEIGHT)


class RowTable(QTableWidget):
    """Tabla de solo lectura que se maneja por filas."""

    def __init__(self, headers, widths, name):
        super().__init__(0, len(headers))
        self.setAccessibleName(name)
        self.setItemDelegate(RowDelegate(self))
        self.setShowGrid(False)
        self.setTabKeyNavigation(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(RowDelegate.ROW_HEIGHT)

        header = self.horizontalHeader()
        header.setHighlightSections(False)
        header.setSectionsClickable(False)
        header.setMinimumSectionSize(40)
        for column, (text, width) in enumerate(zip(headers, widths)):
            item = QTableWidgetItem(text)
            item.setTextAlignment(ALIGN_LEFT if width is None else ALIGN_RIGHT)
            self.setHorizontalHeaderItem(column, item)
            if width is None:
                header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
            else:
                header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
                self.setColumnWidth(column, width)

    def set_cell(self, row, column, text, detail=None, color=None,
                 detail_color=None, bold=False):
        item = QTableWidgetItem(text)
        item.setTextAlignment(ALIGN_LEFT if column == 0 else ALIGN_RIGHT)
        if column == 0:
            item.setToolTip(text)
        item.setData(DETAIL_ROLE, detail)
        item.setData(COLOR_ROLE, color)
        item.setData(DETAIL_COLOR_ROLE, detail_color)
        item.setData(BOLD_ROLE, bold)
        self.setItem(row, column, item)

    def selected_row(self):
        rows = self.selectionModel().selectedRows()
        return rows[0].row() if rows else None

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.viewport().update()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.viewport().update()


class EmptyState(QWidget):
    """Mensaje que ocupa el lugar de una tabla sin filas."""

    def __init__(self, icon_name):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(6)
        layout.addStretch()
        image = QLabel()
        image.setPixmap(icon_pixmap(icon_name, C["border_strong"], size=44))
        image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title = QLabel()
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setFont(font(17, bold=True))
        self.text = QLabel()
        self.text.setProperty("role", "soft")
        layout.addWidget(image)
        layout.addSpacing(6)
        for label in (self.title, self.text):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setWordWrap(True)
            layout.addWidget(label)
        layout.addStretch()

    def set_message(self, title, text):
        self.title.setText(title)
        self.text.setText(text)


class CartTab(QPushButton):
    """Boton de un carrito: nombre, atajo y resumen de lo que contiene."""

    def __init__(self, number, hotkey):
        super().__init__()
        self.setObjectName("cartTab")
        self.setCheckable(True)
        self._number = number
        layout = QGridLayout(self)
        layout.setContentsMargins(12, 7, 12, 7)
        layout.setVerticalSpacing(1)
        layout.setColumnStretch(0, 1)
        name = QLabel(f"Carrito {number}")
        name.setFont(font(14, bold=True))
        key = QLabel(hotkey)
        key.setFont(font(12))
        self.summary = QLabel()
        self.summary.setFont(font(12))

        def update_colors(checked):
            set_role(name, "on" if checked else "")
            for label in (key, self.summary):
                set_role(label, "onSoft" if checked else "soft")

        self.toggled.connect(update_colors)
        update_colors(False)
        layout.addWidget(name, 0, 0)
        layout.addWidget(key, 0, 1)
        layout.addWidget(self.summary, 1, 0, 1, 2)

    def set_cart(self, cart):
        count = len(cart.items)
        if count:
            self.summary.setText(f"{count} prod. · {format_price_cl(cart.get_total())}")
        else:
            self.summary.setText("Vacío")
        self.setAccessibleName(f"Carrito {self._number}, {self.summary.text()}")


class PosApp(QMainWindow):
    _CART_HOTKEYS = ("F7", "F8", "F9")

    def __init__(self, odoo_client, config, save_config):
        super().__init__()
        self.odoo = odoo_client
        self.config = config
        self._save_config = save_config
        # 3 carritos simultaneos
        self._carts = [Cart(), Cart(), Cart()]
        self._current_cart_idx = 0
        self._products = []
        # Recien agregado un producto: otro Enter en la busqueda vacia lo edita
        self._just_added = False
        self._update = None

        self.resize(1180, 740)
        self.setMinimumSize(960, 600)
        self._build_ui()
        self._setup_hotkeys()
        self._apply_config()
        self._refresh_cart()
        self.search_edit.setFocus()
        if can_update():
            self._start_update_checks()

    @property
    def cart(self):
        """Carrito actual."""
        return self._carts[self._current_cart_idx]

    # ── Construccion ─────────────────────────────────────────────────────────
    def _build_ui(self):
        body = QHBoxLayout()
        body.setContentsMargins(14, 14, 14, 14)
        body.setSpacing(14)
        body.addWidget(self._build_products_panel(), 1)
        body.addWidget(self._build_cart_panel(), 1)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_top_bar())
        layout.addLayout(body, 1)
        self.setCentralWidget(central)

        # Un clic no le quita el foco a la busqueda: el escaner sigue escribiendo ahi
        for button in central.findChildren(QPushButton):
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def _build_top_bar(self):
        bar = QFrame()
        bar.setObjectName("topBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(18, 12, 14, 12)
        layout.setSpacing(10)

        names = QVBoxLayout()
        names.setSpacing(0)
        self.caja_label = QLabel()
        self.caja_label.setTextFormat(Qt.TextFormat.PlainText)
        self.caja_label.setFont(font(18, bold=True))
        self.status_label = QLabel()
        self.status_label.setFont(font(13))
        names.addWidget(self.caja_label)
        names.addWidget(self.status_label)
        layout.addLayout(names)
        layout.addSpacing(14)

        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("searchField")
        self.search_edit.setPlaceholderText("Buscar producto o escanear código de barras")
        self.search_edit.setAccessibleName("Buscar producto")
        self.search_edit.addAction(
            icon("search", C["ink_soft"]), QLineEdit.ActionPosition.LeadingPosition)
        self.search_edit.returnPressed.connect(self._on_search)
        self.search_edit.installEventFilter(self)
        layout.addWidget(self.search_edit, 1)
        layout.addSpacing(8)

        self.update_button = make_button("Actualizar", on_click=self._install_update)
        self.update_button.setObjectName("updateButton")
        set_icon(self.update_button, "download", "#ffffff")
        self.update_button.hide()
        layout.addWidget(self.update_button)
        help_button = make_button("Atajos", on_click=self._show_hotkeys)
        set_icon(help_button, "keyboard", "#ffffff")
        settings_button = make_button("Configuración", on_click=self.show_settings)
        set_icon(settings_button, "settings", "#ffffff")
        layout.addWidget(help_button)
        layout.addWidget(settings_button)
        return bar

    @staticmethod
    def _panel():
        panel = QFrame()
        panel.setObjectName("panel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(1, 0, 1, 1)
        layout.setSpacing(0)
        return panel, layout

    def _build_products_panel(self):
        panel, layout = self._panel()

        header = QHBoxLayout()
        header.setContentsMargins(12, 13, 12, 13)
        title = QLabel("Productos")
        title.setFont(font(17, bold=True))
        self.products_hint = QLabel()
        self.products_hint.setProperty("role", "soft")
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.products_hint)
        layout.addLayout(header)

        self.products_table = RowTable(
            ["Producto", "Precio", "Stock"], [None, 110, 84], "Productos encontrados")
        self.products_table.doubleClicked.connect(lambda _index: self._on_product_chosen())
        self.products_table.installEventFilter(self)
        self.products_empty = EmptyState("search")
        self.products_empty.set_message(
            "Busca o escanea un producto",
            "Escribe el nombre o la referencia y presiona Enter.")
        self.products_stack = QStackedWidget()
        self.products_stack.addWidget(self.products_empty)
        self.products_stack.addWidget(self.products_table)
        layout.addWidget(self.products_stack, 1)
        layout.addSpacing(8)  # no tapar las esquinas redondeadas del panel
        return panel

    def _build_cart_panel(self):
        panel, layout = self._panel()

        tabs = QHBoxLayout()
        tabs.setContentsMargins(11, 12, 11, 12)
        tabs.setSpacing(8)
        self.cart_tabs = []
        group = QButtonGroup(self)
        for i, hotkey in enumerate(self._CART_HOTKEYS):
            tab = CartTab(i + 1, hotkey)
            tab.clicked.connect(lambda _checked, n=i: self._switch_cart(n))
            group.addButton(tab)
            tabs.addWidget(tab, 1)
            self.cart_tabs.append(tab)
        layout.addLayout(tabs)

        self.cart_table = RowTable(
            ["Producto", "Cant.", "Precio", "Subtotal"], [None, 60, 104, 118],
            "Productos del carrito")
        self.cart_table.doubleClicked.connect(lambda _index: self._edit_item())
        self.cart_table.itemSelectionChanged.connect(self._update_item_buttons)
        self.cart_table.installEventFilter(self)
        self.cart_empty = EmptyState("cart")
        self.cart_empty.set_message(
            "Carrito vacío", "Los productos que agregues aparecerán aquí.")
        self.cart_stack = QStackedWidget()
        self.cart_stack.addWidget(self.cart_empty)
        self.cart_stack.addWidget(self.cart_table)
        layout.addWidget(self.cart_stack, 1)

        # Acciones sobre el producto seleccionado
        footer = QFrame()
        footer.setObjectName("totalBox")
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(14, 12, 14, 14)
        footer_layout.setSpacing(12)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        minus = make_button("", on_click=lambda: self._change_qty(-1))
        plus = make_button("", on_click=lambda: self._change_qty(1))
        for button, name, tip in ((minus, "minus", "Quitar uno"), (plus, "plus", "Agregar uno")):
            set_icon(button, name, C["ink"])
            button.setToolTip(tip)
            button.setAccessibleName(tip)
            button.setFixedWidth(48)
        edit = make_button("Editar", on_click=self._edit_item)
        set_icon(edit, "edit", C["ink"])
        remove = make_button("Eliminar", "danger", self._remove_item)
        set_icon(remove, "trash", C["red"])
        self.item_buttons = (minus, plus, edit, remove)
        for button in self.item_buttons:
            actions.addWidget(button)
        actions.addStretch()
        self.clear_button = make_button("Vaciar", on_click=self._clear_cart)
        actions.addWidget(self.clear_button)
        footer_layout.addLayout(actions)

        total_row = QHBoxLayout()
        total_text = QLabel("Total a pagar")
        total_text.setFont(font(16))
        self.total_label = QLabel()
        self.total_label.setFont(font(40, bold=True))
        total_row.addWidget(total_text, 0, Qt.AlignmentFlag.AlignVCenter)
        total_row.addStretch()
        total_row.addWidget(self.total_label)
        footer_layout.addLayout(total_row)

        self.checkout_button = QPushButton("Crear presupuesto")
        self.checkout_button.setObjectName("checkoutButton")
        set_icon(self.checkout_button, "check", "#ffffff")
        self.checkout_button.setIconSize(QSize(24, 24))
        self.checkout_button.setToolTip("Ctrl + Enter")
        self.checkout_button.clicked.connect(lambda _checked: self._create_order())
        footer_layout.addWidget(self.checkout_button)
        layout.addWidget(footer)
        return panel

    # ── Teclado ──────────────────────────────────────────────────────────────
    def _setup_hotkeys(self):
        hotkeys = [
            ("F1", self._toggle_focus),
            ("F5", self._remove_item),
            ("Ctrl+Return", self._create_order),
            ("Ctrl+Enter", self._create_order),  # Enter del teclado numerico
        ]
        for i, key in enumerate(self._CART_HOTKEYS):
            hotkeys.append((key, lambda n=i: self._switch_cart(n)))
        for key, handler in hotkeys:
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setAutoRepeat(False)
            shortcut.activated.connect(handler)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.KeyPress:
            is_enter = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
            if watched is self.search_edit:
                # Mantener Enter presionado al agregar no debe abrir la edicion
                return is_enter and event.isAutoRepeat()
            if watched in (self.products_table, self.cart_table):
                if is_enter:
                    if watched is self.products_table:
                        self._on_product_chosen()
                    else:
                        self._edit_item()
                    return True
                if self._type_in_search(event):
                    return True
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event):
        if not self._type_in_search(event):
            super().keyPressEvent(event)

    def _type_in_search(self, event):
        """
        Lleva a la busqueda lo que se escriba fuera de ella. Asi, un codigo escaneado
        con una lista activa se busca, en vez de elegir la fila resaltada.
        """
        text = event.text()
        modifiers = event.modifiers() & (
            Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)
        # Ctrl+Alt es AltGr en Windows: con el se escriben caracteres como @
        if not text.strip() or not text.isprintable() or modifiers in (
                Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.AltModifier):
            return False
        self.search_edit.setFocus()
        self.search_edit.insert(text)
        return True

    def _toggle_focus(self):
        """Alterna el foco entre la busqueda y el carrito."""
        if self.search_edit.hasFocus():
            if self.cart.items:
                if self.cart_table.selected_row() is None:
                    self.cart_table.selectRow(0)
                self.cart_table.setFocus()
        else:
            self.search_edit.clear()
            self.search_edit.setFocus()

    # ── Configuracion y estado ───────────────────────────────────────────────
    def _apply_config(self):
        self.caja = self.config.get("caja", "CAJA-1")
        self.cliente_id = self.config.get("cliente_id", 8)
        self.setWindowTitle(f"POS Odoo {VERSION} - {self.caja}")
        self.caja_label.setText(self.caja)
        color, text = ("#7fe0a0", "Conectado") if self.odoo else ("#ffb4a8", "Sin conexión")
        self.status_label.setText(f'<span style="color:{color}">●</span> {text}')

    def _show_hotkeys(self):
        HotkeysDialog(self).exec()

    def show_settings(self):
        dialog = SettingsDialog(self, self.config)
        if not dialog.exec():
            return
        self.config.update(dialog.new_config)
        self.odoo = dialog.odoo
        self._apply_config()
        try:
            self._save_config(self.config)
        except OSError as e:
            show_error(self, "Configuración",
                       f"Conectado, pero no se pudo guardar la configuración:\n{e}")
            return
        show_info(self, "Conexión exitosa", "Conectado a Odoo correctamente.")

    def _require_odoo(self):
        if self.odoo:
            return True
        show_warning(self, "Sin conexión",
                     "Configura primero la conexión con Odoo, en el botón Configuración.")
        return False

    # ── Actualizaciones ──────────────────────────────────────────────────────
    def _start_update_checks(self):
        self._update_task = BackgroundTask(self)
        self._update_task.done.connect(self._on_update_checked)
        self._update_timer = QTimer(self)
        self._update_timer.timeout.connect(lambda: self._update_task.start(check_for_update))
        self._update_timer.start(UPDATE_CHECK_MS)

        def first_check():
            remove_old_version()
            return check_for_update()

        self._update_task.start(first_check)

    def _on_update_checked(self, update, error):
        # Sin internet o sin versiones publicadas no se molesta al cajero
        if error is None and update:
            self._update = update
            self.update_button.setToolTip(f"Instalar la versión {update['version']}")
            self.update_button.show()

    def _install_update(self):
        if any(cart.items for cart in self._carts):
            show_warning(self, "Actualizar POS",
                         "Termina o vacía los carritos antes de actualizar: "
                         "el POS se reiniciará.")
            return
        if not ask_confirm(self, "Actualizar POS",
                           f"¿Instalar la versión {self._update['version']}? "
                           "El POS se reiniciará al terminar.", "Actualizar"):
            return
        if UpdateDialog(self, self._update).exec():
            QApplication.quit()

    # ── Busqueda ─────────────────────────────────────────────────────────────
    @staticmethod
    def _barcode_from(query):
        """Retorna el codigo de barras si la consulta parece uno, o None."""
        if query.isdigit() and len(query) >= 8:
            return query
        upper = query.upper()
        if upper.startswith("LL") and upper[2:].isdigit():
            return upper
        return None

    def _on_search(self):
        query = self.search_edit.text().strip()
        if not query and self._just_added:
            self._edit_item()
            return
        if not self._require_odoo() or not query:
            return
        self._set_just_added(False)

        barcode = self._barcode_from(query)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        error = None
        try:
            if barcode:
                products = self.odoo.search_by_barcode(barcode)
            else:
                products = self.odoo.search_products(query)
        except Exception as e:
            error = e
        finally:
            QApplication.restoreOverrideCursor()
        if error is not None:
            show_error(self, "Error", f"Error al buscar: {error}")
            return

        self._show_products(products, query)
        self.search_edit.clear()
        if len(products) == 1:
            self._add_product(products[0])
        elif products:
            # Varios resultados: enfocar el listado para navegar con flechas
            self.products_table.selectRow(0)
            self.products_table.setFocus()

    def _show_products(self, products, query):
        self._products = products
        table = self.products_table
        table.clearSelection()
        table.setRowCount(len(products))
        for row, product in enumerate(products):
            stock = int(product.get("qty_available") or 0)
            stock_color = None
            if stock <= 0:
                stock_color = C["red"]
            elif stock < LOW_STOCK:
                stock_color = C["amber"]
            codes = [product.get("default_code"), product.get("barcode")]
            table.set_cell(row, 0, product["name"],
                           detail=" · ".join(code for code in codes if code))
            table.set_cell(row, 1, format_price_cl(product["list_price"]), bold=True)
            table.set_cell(row, 2, str(stock), color=stock_color, bold=bool(stock_color))
        table.scrollToTop()

        self._update_products_hint()
        if products:
            self.products_stack.setCurrentWidget(table)
        else:
            self.products_empty.set_message(
                f"Sin resultados para «{query}»",
                "Revisa el código o prueba con otra parte del nombre.")
            self.products_stack.setCurrentWidget(self.products_empty)

    def _set_just_added(self, just_added):
        self._just_added = just_added
        self._update_products_hint()

    def _update_products_hint(self):
        if self._just_added:
            self.products_hint.setText("Enter otra vez para editar")
        elif self._products:
            self.products_hint.setText("Enter o doble clic para agregar")
        else:
            self.products_hint.clear()

    def _on_product_chosen(self):
        row = self.products_table.selected_row()
        if row is not None:
            self._add_product(self._products[row])

    def _add_product(self, product):
        self.search_edit.setFocus()
        if product["id"] in MERMA_IDS:
            self._add_merma(product)
        else:
            self.cart.add_item(product)
            self._refresh_cart(self._find_item(product["id"]))
            self._set_just_added(True)

    def _add_merma(self, product):
        """La merma se agrega con cantidad 1 y el precio que ingrese el cajero."""
        dialog = ItemDialog(self, product["name"], product["list_price"],
                            accept_text="Agregar")
        if not dialog.exec():
            return
        idx = self._find_item(product["id"])
        if idx is None:
            self.cart.add_item_custom(product, qty=1, price_unit=dialog.price)
        else:
            self.cart.update_qty(idx, 1)
            self.cart.update_price(idx, dialog.price)
        self._refresh_cart(self._find_item(product["id"]))
        self._set_just_added(True)

    # ── Carrito ──────────────────────────────────────────────────────────────
    def _find_item(self, product_id):
        for idx, item in enumerate(self.cart.items):
            if item["product_id"] == product_id:
                return idx
        return None

    def _switch_cart(self, cart_num):
        self._current_cart_idx = cart_num
        self._refresh_cart()
        self.search_edit.setFocus()

    def _refresh_cart(self, select=None):
        """Redibuja el carrito y deja seleccionada la fila `select`, si se indica."""
        items = self.cart.items
        table = self.cart_table
        table.clearSelection()
        table.setRowCount(len(items))
        for row, item in enumerate(items):
            price, list_price = item["price_unit"], item.get("list_price", item["price_unit"])
            original = saving = None
            if list_price > 0 and price < list_price:
                percent = (1 - price / list_price) * 100
                original = f"lista {format_price_cl(list_price)}"
                saving = f"-{format_price_cl((list_price - price) * item['qty'])} ({percent:.0f}%)"
            table.set_cell(row, 0, item["name"])
            table.set_cell(row, 1, format_qty(item["qty"]))
            table.set_cell(row, 2, format_price_cl(price), detail=original)
            table.set_cell(row, 3, format_price_cl(item["qty"] * price),
                           detail=saving, detail_color=C["amber"], bold=True)
        if select is not None and items:
            table.selectRow(min(select, len(items) - 1))

        self.cart_stack.setCurrentWidget(table if items else self.cart_empty)
        self.total_label.setText(format_price_cl(self.cart.get_total()))
        self.clear_button.setEnabled(bool(items))
        self.checkout_button.setEnabled(bool(items))
        for tab, cart in zip(self.cart_tabs, self._carts):
            tab.set_cart(cart)
        self.cart_tabs[self._current_cart_idx].setChecked(True)
        self._update_item_buttons()
        self._set_just_added(False)

    def _update_item_buttons(self):
        row = self.cart_table.selected_row()
        selected = row is not None and row < len(self.cart.items)
        is_merma = selected and self.cart.items[row]["product_id"] in MERMA_IDS
        minus, plus, edit, remove = self.item_buttons
        # La merma siempre lleva cantidad 1
        minus.setEnabled(selected and not is_merma)
        plus.setEnabled(selected and not is_merma)
        edit.setEnabled(selected)
        remove.setEnabled(selected)

    def _change_qty(self, delta):
        idx = self.cart_table.selected_row()
        if idx is not None:
            self.cart.update_qty(idx, self.cart.items[idx]["qty"] + delta)
            self._refresh_cart(idx)

    def _edit_item(self):
        idx = self.cart_table.selected_row()
        if idx is None:
            return
        item = self.cart.items[idx]
        is_merma = item["product_id"] in MERMA_IDS
        dialog = ItemDialog(
            self, item["name"], item["price_unit"],
            qty=None if is_merma else item["qty"],
            list_price=None if is_merma else item["list_price"],
        )
        if dialog.exec():
            self.cart.update_qty(idx, 1 if is_merma else dialog.qty)
            self.cart.update_price(idx, dialog.price)
            self._refresh_cart(idx)
            self.search_edit.setFocus()

    def _remove_item(self):
        idx = self.cart_table.selected_row()
        if idx is not None:
            self.cart.remove_item(idx)
            self._refresh_cart(idx)
            self.search_edit.setFocus()

    def _clear_cart(self):
        if self.cart.items and ask_confirm(
                self, "Vaciar carrito",
                f"¿Eliminar todos los productos del carrito {self._current_cart_idx + 1}?",
                "Vaciar"):
            self.cart.clear()
            self._refresh_cart()
            self.search_edit.setFocus()

    # ── Crear presupuesto ────────────────────────────────────────────────────
    def _create_order(self):
        if not self._require_odoo():
            return
        if not self.cart.items:
            show_warning(self, "Carrito vacío", "Agrega productos al carrito.")
            return

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        error = None
        try:
            order = self.odoo.create_sale_order(
                self.cliente_id, self.cart.get_lines(), self.caja)
        except Exception as e:
            error = e
        finally:
            QApplication.restoreOverrideCursor()
        if error is not None:
            show_error(self, "Error", f"No se pudo crear el presupuesto:\n{error}")
            return

        show_info(self, "Presupuesto creado", f"Pedido: {order['name']}")

        try:
            print_ticket(
                empresa=self.config.get("empresa_nombre", "Mi empresa"),
                caja=self.caja,
                order_name=order["name"],
                items=self.cart.items,
                total=self.cart.get_total(),
                printer_vendor_id=self.config.get("printer_vendor_id", "0x04b8"),
                printer_product_id=self.config.get("printer_product_id", "0x0202"),
                printer_mode=self.config.get("printer_mode", "usb"),
                printer_name=self.config.get("printer_name", ""),
            )
        except Exception as e:
            show_warning(self, "Impresora", f"No se pudo imprimir el ticket:\n{e}")

        self.cart.clear()
        self._refresh_cart()
        self.search_edit.setFocus()
