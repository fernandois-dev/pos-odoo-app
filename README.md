# POS Odoo

Punto de venta de escritorio para Windows, conectado a Odoo: busca productos, maneja tres carritos,
crea presupuestos e imprime tickets térmicos.

## Instalar

1. Descarga `POS_Odoo.exe` desde la [última versión](https://github.com/fernandois-dev/pos-odoo-app/releases/latest)
   y guárdalo en una carpeta donde el usuario pueda escribir, no en "Archivos de programa".
2. Ábrelo y completa la conexión con Odoo. Los datos quedan en `config.json`, junto al programa.

Cuando hay una versión nueva aparece el botón **Actualizar**. La configuración se conserva.

## Publicar una versión

En **Actions > Publicar version > Run workflow**, escribe un número mayor al anterior, por ejemplo `1.0.1`.

## Desarrollo

```bash
uv sync
uv run python main.py
uv run pytest
```

## Licencia

[GPL-3.0](LICENSE). La interfaz usa PyQt6, que se distribuye con esa licencia.
