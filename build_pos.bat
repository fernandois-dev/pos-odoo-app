@echo off
setlocal EnableExtensions

cd /d "%~dp0"
echo ==========================================
echo  POS Odoo - Build EXE
echo ==========================================

where uv >nul 2>&1
if errorlevel 1 (
  echo [ERROR] No se encontro 'uv' en PATH.
  echo         Instala uv o agrega su ruta al PATH.
  exit /b 1
)

echo [1/4] Cerrando POS_Odoo.exe si esta abierto...
taskkill /F /IM POS_Odoo.exe >nul 2>&1

echo [2/4] Limpiando artefactos previos...
if exist build rmdir /S /Q build
if exist dist rmdir /S /Q dist

echo [3/4] Sincronizando dependencias del proyecto...
uv sync
if errorlevel 1 (
  echo [ERROR] Fallo 'uv sync'.
  exit /b 1
)

echo [4/4] Compilando con PyInstaller (spec)...
uv run --with pyinstaller pyinstaller POS_Odoo.spec --noconfirm --clean
if errorlevel 1 (
  echo [ERROR] La compilacion fallo.
  exit /b 1
)

echo.
echo [OK] Compilacion completada.
echo      Ejecutable: dist\POS_Odoo.exe
echo.
pause
exit /b 0
