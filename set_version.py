"""Escribe version.py antes de compilar: python set_version.py 1.2.0 URL_DE_RELEASES"""

import re
import sys
from pathlib import Path


def main(version, releases_url):
    if not re.fullmatch(r"(0|[1-9]\d*)(\.(0|[1-9]\d*)){2}", version):
        sys.exit(f"Version invalida: {version!r}. Usa tres numeros, por ejemplo 1.2.0")
    path = Path(__file__).with_name("version.py")
    text = path.read_text(encoding="utf-8")
    for name, value in (("VERSION", version), ("RELEASES_URL", releases_url)):
        text, count = re.subn(rf"^{name} = .*$", lambda _m: f'{name} = "{value}"',
                              text, flags=re.M)
        if count != 1:
            sys.exit(f"No se encontro {name} en version.py")
    path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
