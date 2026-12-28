import json
import os
import sys
import traceback

from PyQt6.QtCore import QLibraryInfo, QLocale, QTimer, QTranslator
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from dialogs import show_error
from odoo_client import OdooClient
from pos_app import PosApp
from theme import apply_theme
from updater import can_update, check_for_update, download_update, install_and_restart

CONFIG_FILE = "config.json"

DEFAULT_CONFIG = {
    "odoo_url": "",
    "odoo_db": "",
    "odoo_user": "",
    "odoo_password": "",
    "caja": "CAJA-1",
    "cliente_id": 8,
    "printer_vendor_id": "0x04b8",
    "printer_product_id": "0x0202",
    "printer_mode": "usb",
    "printer_name": "",
    "empresa_nombre": "Mi empresa",
}


def load_config():
    try:
        with open(CONFIG_FILE, "r") as f:
            saved = json.load(f)
        # Merge with defaults so new keys are always present
        config = {**DEFAULT_CONFIG, **saved}
    except (FileNotFoundError, json.JSONDecodeError):
        config = dict(DEFAULT_CONFIG)
    return config


def save_config(config):
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


def try_connect(config):
    """Attempt connection to Odoo. Returns OdooClient or None."""
    if not all([config.get("odoo_url"), config.get("odoo_db"),
                config.get("odoo_user"), config.get("odoo_password")]):
        return None
    try:
        return OdooClient(
            config["odoo_url"],
            config["odoo_db"],
            config["odoo_user"],
            config["odoo_password"],
        )
    except Exception:
        return None


def resource_path(name):
    """Ruta de un archivo incluido con la app, tambien dentro del .exe."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def report_exception(exc_type, exc, tb):
    """Muestra los errores no controlados. Sin esto, PyQt cierra la aplicacion."""
    if sys.stderr is not None:  # None en el .exe sin consola
        traceback.print_exception(exc_type, exc, tb)
    show_error(QApplication.activeWindow(), "Error inesperado", f"{exc_type.__name__}: {exc}")


def update_now():
    """Con --actualizar instala sin preguntar la ultima version, si hay una nueva, y la abre."""
    update = check_for_update()
    if update:
        install_and_restart(download_update(update))
    return update is not None


def main():
    if "--actualizar" in sys.argv and can_update() and update_now():
        return
    app = QApplication(sys.argv)
    sys.excepthook = report_exception
    app.setWindowIcon(QIcon(resource_path("pos.ico")))
    # Textos propios de Qt (menu contextual de los campos, etc.) en espanol
    translator = QTranslator()
    if translator.load(QLocale("es"), "qtbase", "_",
                       QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
    apply_theme(app)

    config = load_config()
    odoo = try_connect(config)

    window = PosApp(odoo, config, save_config)
    window.show()
    if odoo is None:
        QTimer.singleShot(0, window.show_settings)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
