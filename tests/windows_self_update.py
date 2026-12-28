"""
Prueba real en Windows (la corre GitHub Actions): el .exe 0.0.1 se actualiza al 0.0.2
desde un servidor local. Uso: python windows_self_update.py viejo.exe nuevo.exe PUERTO
"""

import functools
import hashlib
import http.server
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def running():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq POS_Odoo.exe", "/NH"],
                         capture_output=True, text=True).stdout
    return out.count("POS_Odoo.exe")


def main(old, new, port):
    root = Path(tempfile.mkdtemp())
    latest = root / "releases/latest/download"
    files = root / "releases/download/v0.0.2"
    till = root / "caja"
    for folder in (latest, files, till):
        folder.mkdir(parents=True)
    shutil.copy(new, files / "POS_Odoo.exe")
    (latest / "latest.json").write_text(
        json.dumps({"version": "0.0.2", "sha256": digest(Path(new))}))
    config = {"caja": "CAJA-PRUEBA"}
    (till / "config.json").write_text(json.dumps(config))
    exe = Path(shutil.copy(old, till / "POS_Odoo.exe"))

    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=str(root / "releases"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", int(port)), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    subprocess.run([str(exe), "--actualizar"], cwd=till, timeout=120, check=True)
    assert digest(exe) == digest(Path(new)), "el .exe no se reemplazo"

    # La version nueva borra la anterior al abrirse: prueba que arranco bien
    deadline = time.time() + 90
    while (till / "POS_Odoo.exe.old").exists() and time.time() < deadline:
        time.sleep(1)
    time.sleep(5)
    assert not (till / "POS_Odoo.exe.old").exists(), "la version nueva no arranco"
    assert running(), "la version nueva se cerro sola"
    assert json.loads((till / "config.json").read_text()) == config
    subprocess.run(["taskkill", "/F", "/T", "/IM", "POS_Odoo.exe"], check=False)
    print("OK: actualizado de 0.0.1 a 0.0.2")


if __name__ == "__main__":
    main(*sys.argv[1:])
