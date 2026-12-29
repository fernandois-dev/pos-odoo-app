# POS Odoo

## Descripcion
Sistema de Punto de Venta (POS) de escritorio que se conecta a Odoo via XML-RPC para buscar productos, gestionar un carrito de compras, crear presupuestos (sale.order) e imprimir tickets termicos.

## Stack
- **Python 3.13** (ver `.python-version`)
- **PyQt6** para la interfaz grafica
- **xmlrpc.client** para comunicacion con Odoo
- **python-escpos** para impresion de tickets termicos (ESC/POS)
- **uv** como gestor de paquetes (ver `pyproject.toml`)

## Estructura del proyecto
```
main.py          # Punto de entrada. Carga config, intenta conexion, lanza PosApp
pos_app.py       # Ventana principal: busqueda, productos, carritos, creacion del presupuesto
dialogs.py       # Dialogos: avisos, edicion de item, atajos, configuracion
theme.py         # Colores, hoja de estilos (QSS) e iconos
formatting.py    # Formato y lectura de precios y cantidades
odoo_client.py   # Cliente XML-RPC para Odoo (auth, busqueda, creacion de ordenes)
cart.py           # Logica del carrito de compras (items, cantidades, totales)
printer.py       # Impresion de tickets via ESC/POS USB
updater.py       # Busca, descarga e instala versiones nuevas del .exe desde GitHub
version.py       # Numero de version y URL de publicacion (los fija set_version.py al publicar)
tests/           # Pruebas (pytest) con un Odoo simulado
config.json      # Parametros de conexion y configuracion (generado por la app)
requirements.txt # Dependencias pip
pyproject.toml   # Metadata del proyecto
```

## Configuracion
Los parametros de conexion se guardan en `config.json`:
- `odoo_url`: URL del servidor Odoo (ej: `http://localhost:8069`)
- `odoo_db`: nombre de la base de datos
- `odoo_user`: usuario de Odoo
- `odoo_password`: contrasena
- `caja`: nombre identificador de la caja (ej: `CAJA-1`). Solo se muestra en la ventana y el ticket; en Odoo la venta se identifica por `odoo_user`
- `cliente_id`: ID del partner por defecto para los presupuestos

La app arranca sin conexion si los parametros no estan configurados y abre automaticamente el dialogo de configuracion.

## Comandos
```bash
# Activar entorno virtual
.venv/Scripts/activate

# Ejecutar la aplicacion
python main.py

# Instalar dependencias
pip install -r requirements.txt

# Ejecutar las pruebas (no necesitan Odoo ni impresora)
uv run pytest
```

## Publicar una version
En GitHub: Actions > "Publicar version" > Run workflow, con un numero mayor al anterior (ej: `1.2.0`).
Compila el .exe, crea el Release y las cajas ofrecen el boton "Actualizar" al abrir el POS o en un maximo de 2 horas.
Los cambios que solo se suben a git no llegan a las cajas.

## Convenciones
- Idioma de la interfaz: **espanol**
- Codigo y comentarios: espanol para textos de usuario, ingles para nombres de variables/funciones
- GUI construida con PyQt6 (widgets). Colores y estilos solo en `theme.py`
- La app debe arrancar siempre, incluso sin config.json o sin conexion a Odoo
- `config.json` no se versiona (contiene credenciales)
