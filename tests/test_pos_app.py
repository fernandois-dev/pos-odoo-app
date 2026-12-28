"""Pruebas de la ventana principal con un Odoo simulado."""

import pytest
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

import dialogs
import pos_app
from theme import apply_theme


def product(pid, name, price, barcode):
    return {"id": pid, "name": name, "list_price": price, "barcode": barcode,
            "default_code": False, "qty_available": 10.0}


COFFEE = product(1, "Café molido", 4990.0, "7801234500001")
BEANS = product(2, "Café en grano", 1680.67, "7801234500002")
MUG = product(3, "Taza", 2990.0, "7801234500003")
MERMA = product(53956, "Merma", 1000.0, "LL123")
PRODUCTS = [COFFEE, BEANS, MUG, MERMA]


class FakeOdoo:
    def __init__(self):
        self.orders = []
        self.fail = False

    def search_products(self, query):
        return [p for p in PRODUCTS if query.lower() in p["name"].lower()]

    def search_by_barcode(self, barcode):
        return [p for p in PRODUCTS if p["barcode"] == barcode]

    def create_sale_order(self, partner_id, lines, ref):
        if self.fail:
            raise ConnectionError("sin red")
        self.orders.append((partner_id, lines, ref))
        return {"id": 1, "name": "S00001"}


@pytest.fixture(scope="session")
def app():
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    return app


@pytest.fixture
def messages(monkeypatch):
    shown = []
    for name in ("show_info", "show_warning", "show_error"):
        monkeypatch.setattr(pos_app, name,
                            lambda _parent, title, _text, n=name: shown.append((n, title)))
    return shown


@pytest.fixture
def tickets(monkeypatch):
    printed = []
    monkeypatch.setattr(
        pos_app, "print_ticket",
        lambda **kw: printed.append({**kw, "items": [dict(i) for i in kw["items"]]}))
    return printed


@pytest.fixture
def window(app, messages, tickets):
    w = pos_app.PosApp(FakeOdoo(), {"caja": "CAJA-9", "cliente_id": 8}, lambda _c: None)
    w.show()
    w.activateWindow()
    QTest.qWaitForWindowActive(w)
    yield w
    w.close()


def type_keys(text, enter=True):
    """Escribe donde este el foco, como un lector de codigos. QTest solo acepta ASCII."""
    for char in text:
        QTest.keyClicks(QApplication.focusWidget(), char)
    if enter:
        QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_Return)


def press(key, modifier=Qt.KeyboardModifier.NoModifier):
    QTest.keyClick(QApplication.focusWidget(), key, modifier)


def cart_contents(window):
    return [(i["name"], i["qty"], i["price_unit"]) for i in window.cart.items]


def fill_dialog(monkeypatch, price=None, qty=None):
    """Hace que ItemDialog se complete y confirme solo."""
    def run(dialog):
        for edit, value in ((dialog.qty_edit, qty), (dialog.price_edit, price)):
            if value is not None:
                edit.selectAll()
                QTest.keyClicks(edit, value)
        dialog._confirm()
        return dialog.result()
    monkeypatch.setattr(dialogs.ItemDialog, "exec", run)


def test_single_result_goes_to_cart(window):
    type_keys("taza")
    type_keys(COFFEE["barcode"])
    type_keys(COFFEE["barcode"])
    assert cart_contents(window) == [("Taza", 1, 2990.0), ("Café molido", 2, 4990.0)]
    assert window.total_label.text() == "$12.970"
    assert window.search_edit.hasFocus() and window.search_edit.text() == ""


def test_choose_from_results_with_arrows(window):
    type_keys("caf")
    assert window.products_table.hasFocus()
    press(Qt.Key.Key_Down)
    press(Qt.Key.Key_Return)
    assert cart_contents(window) == [("Café en grano", 1, 1680.67)]
    assert window.search_edit.hasFocus()


def test_second_enter_edits_product_chosen_with_arrows(window, monkeypatch):
    type_keys("taza")
    type_keys("caf")
    press(Qt.Key.Key_Down)
    press(Qt.Key.Key_Return)
    fill_dialog(monkeypatch, qty="0,7")
    press(Qt.Key.Key_Return)
    assert cart_contents(window) == [("Taza", 1, 2990.0), ("Café en grano", 0.7, 1680.67)]
    assert window.search_edit.hasFocus()


def test_second_enter_edits_scanned_product(window, monkeypatch):
    type_keys(COFFEE["barcode"])
    fill_dialog(monkeypatch, qty="0.7")
    press(Qt.Key.Key_Enter)
    assert cart_contents(window) == [("Café molido", 0.7, 4990.0)]


def test_enter_does_not_edit_when_product_was_not_just_added(window, monkeypatch):
    monkeypatch.setattr(dialogs.ItemDialog, "exec", lambda _d: pytest.fail("no debe editar"))
    press(Qt.Key.Key_Return)
    # Escanear seguido, aunque sea el mismo producto
    for item in (COFFEE, COFFEE, MUG):
        type_keys(item["barcode"])
    # Enter mantenido
    QApplication.sendEvent(window.search_edit, QKeyEvent(
        QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier, "\r", True))
    # Una busqueda sin resultados no debe editar el producto anterior
    type_keys("zzz")
    press(Qt.Key.Key_Return)
    type_keys("taza")
    press(Qt.Key.Key_F8)
    press(Qt.Key.Key_Return)
    press(Qt.Key.Key_F7)
    assert [i[1] for i in cart_contents(window)] == [2, 2]


def test_barcode_scanned_as_quantity_is_rejected(window):
    dialog = dialogs.ItemDialog(window, "Taza", 2990.0, qty=1)
    dialog.qty_edit.setText(COFFEE["barcode"])
    dialog._confirm()
    assert not dialog.result() and dialog.qty == 1
    assert "código de barras" in dialog.error_label.text()


def test_scanning_with_results_open_adds_the_scanned_product(window):
    type_keys("caf")
    type_keys(MUG["barcode"])
    assert cart_contents(window) == [("Taza", 1, 2990.0)]


def test_scanning_with_cart_focused(window):
    type_keys("taza")
    press(Qt.Key.Key_F1)
    assert window.cart_table.hasFocus()
    type_keys(COFFEE["barcode"])
    assert [i[0] for i in cart_contents(window)] == ["Taza", "Café molido"]


@pytest.mark.parametrize("key", [Qt.Key.Key_Return, Qt.Key.Key_Enter])
def test_ctrl_enter_with_results_open_does_not_add_product(window, tickets, key):
    type_keys("taza")
    type_keys("caf")
    press(key, Qt.KeyboardModifier.ControlModifier)
    (partner, lines, ref), = window.odoo.orders
    assert (partner, ref) == (8, "CAJA-9")
    assert [(line["product_id"], line["product_uom_qty"]) for line in lines] == [(3, 1)]
    assert tickets[0]["order_name"] == "S00001" and tickets[0]["total"] == 2990.0
    assert not window.cart.items


def test_failed_order_keeps_cart(window, messages, tickets):
    type_keys("taza")
    window.odoo.fail = True
    press(Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    assert messages == [("show_error", "Error")]
    assert len(window.cart.items) == 1 and not tickets


def test_three_independent_carts(window):
    type_keys("taza")
    press(Qt.Key.Key_F8)
    assert not window.cart.items
    type_keys("grano")
    press(Qt.Key.Key_F7)
    assert cart_contents(window) == [("Taza", 1, 2990.0)]
    assert "1 prod." in window.cart_tabs[1].summary.text()


def test_edit_quantity_keeps_exact_price(window, monkeypatch):
    type_keys("grano")
    fill_dialog(monkeypatch, qty="2,5")
    press(Qt.Key.Key_F1)
    press(Qt.Key.Key_Return)
    assert cart_contents(window) == [("Café en grano", 2.5, 1680.67)]


def test_edit_price_with_thousands_separator(window, monkeypatch):
    type_keys("taza")
    fill_dialog(monkeypatch, price="2.500")
    window._edit_item()
    assert cart_contents(window) == [("Taza", 1, 2500.0)]


def test_quantity_buttons_and_f5(window):
    type_keys("taza")
    window._change_qty(1)
    assert window.cart.items[0]["qty"] == 2
    press(Qt.Key.Key_F5)
    assert not window.cart.items
    press(Qt.Key.Key_F5)  # sin seleccion no hace nada


def test_merma_asks_price_and_has_fixed_quantity(window, monkeypatch):
    fill_dialog(monkeypatch, price="3500")
    type_keys("LL123")
    assert cart_contents(window) == [("Merma", 1, 3500.0)]
    assert not window.item_buttons[1].isEnabled()


def test_no_connection_and_no_results(window, messages):
    type_keys("zzz")
    assert window.products_stack.currentWidget() is window.products_empty
    window.odoo = None
    type_keys("taza")
    assert messages == [("show_warning", "Sin conexión")]


def test_settings_keep_printer_that_is_not_detected(app, monkeypatch):
    monkeypatch.setattr(dialogs, "detect_windows_printers", lambda: ["PDF"])
    monkeypatch.setattr(dialogs, "detect_thermal_printers", lambda: [])
    dialog = dialogs.SettingsDialog(
        None, {"printer_mode": "win32", "printer_name": "80mm Series Printer"})
    config = dialog._printer_config()
    assert (config["printer_mode"], config["printer_name"]) == ("win32", "80mm Series Printer")


def test_settings_manual_usb_ids(app, monkeypatch):
    monkeypatch.setattr(dialogs, "detect_windows_printers", lambda: ["PDF"])
    monkeypatch.setattr(dialogs, "detect_thermal_printers", lambda: [])
    dialog = dialogs.SettingsDialog(None, {
        "printer_mode": "usb", "printer_vendor_id": "0x0519", "printer_product_id": "0x0011"})
    assert not dialog.edits["printer_vendor_id"].isHidden()
    assert dialog._printer_config()["printer_vendor_id"] == "0x0519"


def test_update_button_appears_only_with_a_new_version(window):
    window._on_update_checked(None, None)
    window._on_update_checked(None, OSError("sin internet"))
    assert not window.update_button.isVisible()
    window._on_update_checked({"version": "2.0.0", "sha256": ""}, None)
    assert window.update_button.isVisible()


def test_update_waits_for_open_carts(window, messages, monkeypatch):
    monkeypatch.setattr(pos_app, "UpdateDialog", lambda *_a: pytest.fail("no debe instalar"))
    window._on_update_checked({"version": "2.0.0", "sha256": ""}, None)
    type_keys("taza")
    press(Qt.Key.Key_F8)  # el carrito con productos ya no es el que se ve
    window.update_button.click()
    assert messages == [("show_warning", "Actualizar POS")]


@pytest.mark.parametrize("error, installed", [(None, True), (OSError("sin red"), False)])
def test_update_dialog(window, monkeypatch, error, installed):
    calls = []

    def download(_update, on_progress, is_cancelled):
        on_progress(50)
        if error:
            raise error
        return "nuevo.exe"

    monkeypatch.setattr(dialogs, "download_update", download)
    monkeypatch.setattr(dialogs, "install_and_restart", calls.append)
    monkeypatch.setattr(dialogs, "show_error", lambda *_a: None)
    assert bool(dialogs.UpdateDialog(window, {"version": "2.0.0"}).exec()) is installed
    assert calls == (["nuevo.exe"] if installed else [])
