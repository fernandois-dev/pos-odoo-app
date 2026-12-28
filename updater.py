"""
updater.py - Actualizacion del .exe desde las versiones publicadas en GitHub.

Cada version publicada trae POS_Odoo.exe y latest.json, que indica el numero de
version y el SHA-256 del .exe. config.json esta fuera del .exe y no se toca.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from version import RELEASES_URL, VERSION

EXE_NAME = "POS_Odoo.exe"
TIMEOUT = 20
MAX_MANIFEST_BYTES = 10_000


class UpdateError(Exception):
    """Error con un mensaje apto para mostrar al cajero."""


class UpdateCancelled(Exception):
    pass


def can_update():
    """Solo el .exe se reemplaza a si mismo; desde el codigo se usa git."""
    return sys.platform == "win32" and getattr(sys, "frozen", False)


def _parse_version(text):
    if not isinstance(text, str) or not re.fullmatch(r"\d+\.\d+\.\d+", text):
        raise ValueError(f"version invalida: {text!r}")
    return tuple(int(part) for part in text.split("."))


def check_for_update():
    """Retorna {"version", "sha256"} si hay una version mas nueva, o None."""
    url = f"{RELEASES_URL}/latest/download/latest.json"
    with urllib.request.urlopen(url, timeout=TIMEOUT) as response:
        manifest = json.loads(response.read(MAX_MANIFEST_BYTES))
    if _parse_version(manifest["version"]) <= _parse_version(VERSION):
        return None
    return {"version": manifest["version"], "sha256": manifest["sha256"].lower()}


def download_update(update, exe=None, on_progress=lambda percent: None,
                    is_cancelled=lambda: False):
    """Descarga el nuevo .exe junto al actual, lo verifica y retorna su ruta."""
    exe = Path(exe or sys.executable)
    new = exe.with_name(exe.name + ".new")
    url = f"{RELEASES_URL}/download/v{update['version']}/{EXE_NAME}"
    digest = hashlib.sha256()
    done = 0
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as response, open(new, "wb") as f:
            total = int(response.headers.get("Content-Length") or 0)
            while chunk := response.read(256 * 1024):
                if is_cancelled():
                    raise UpdateCancelled
                f.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if total:
                    on_progress(done * 100 // total)
        if digest.hexdigest() != update["sha256"]:
            raise UpdateError("La descarga llegó dañada o incompleta. Inténtalo de nuevo.")
    except PermissionError as e:
        raise UpdateError(
            f"No hay permiso para escribir en la carpeta del POS:\n{exe.parent}") from e
    except BaseException:
        new.unlink(missing_ok=True)
        raise
    return new


def install_and_restart(new, exe=None):
    """
    Pone `new` en el lugar del .exe en uso y lo abre. Despues de llamarla hay que
    cerrar la app de inmediato: PyInstaller lee los modulos desde el .exe reemplazado.
    """
    exe = Path(exe or sys.executable)
    old = exe.with_name(exe.name + ".old")
    try:
        # Windows no deja sobrescribir un .exe abierto, pero si renombrarlo
        os.replace(exe, old)
        try:
            os.replace(new, exe)
            # Sin esto, el nuevo proceso reutilizaria los archivos temporales del actual
            env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
            subprocess.Popen([str(exe)], env=env)
        except OSError:
            os.replace(old, exe)
            raise
    except OSError as e:
        raise UpdateError(f"No se pudo reemplazar el programa:\n{e}") from e


def remove_old_version(exe=None, attempts=10, wait=1.0):
    """Borra el .exe anterior, que puede tardar unos segundos en cerrarse."""
    exe = Path(exe or sys.executable)
    old = exe.with_name(exe.name + ".old")
    for _ in range(attempts):
        try:
            old.unlink(missing_ok=True)
            return True
        except OSError:
            time.sleep(wait)
    return False
