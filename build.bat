@echo off
setlocal EnableDelayedExpansion

title Compilando FormateadorMD...
echo ============================================================
echo   Formateador MD ^> PDF  --  Build Script
echo ============================================================
echo.

:: ---------------------------------------------------------------------------
:: Comprobar que Python esta disponible
:: ---------------------------------------------------------------------------
where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python no encontrado en el PATH.
    echo         Instala Python 3.9+ desde https://www.python.org/downloads/
    echo         y asegurate de marcar "Add Python to PATH" durante la instalacion.
    pause
    exit /b 1
)

for /f "tokens=*" %%v in ('python --version 2^>^&1') do set PY_VER=%%v
echo   Python detectado: %PY_VER%
echo.

:: ---------------------------------------------------------------------------
:: Comprobar / instalar dependencias
:: ---------------------------------------------------------------------------
echo [1/3] Verificando dependencias...

python -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo   Instalando PyInstaller...
    python -m pip install pyinstaller --quiet
    if errorlevel 1 (
        echo [ERROR] No se pudo instalar PyInstaller.
        pause
        exit /b 1
    )
)

python -c "import customtkinter" >nul 2>&1
if errorlevel 1 (
    echo   Instalando customtkinter...
    python -m pip install customtkinter --quiet
)

python -c "import mistune, pypdf, playwright" >nul 2>&1
if errorlevel 1 (
    echo   Instalando dependencias del proyecto...
    python -m pip install -r requirements.txt --quiet
    if errorlevel 1 (
        echo [ERROR] No se pudieron instalar las dependencias.
        pause
        exit /b 1
    )
)

echo   Dependencias OK.
echo.

:: ---------------------------------------------------------------------------
:: Verificar Chromium de Playwright
:: ---------------------------------------------------------------------------
echo [2/3] Verificando Chromium de Playwright...

python -c "import pathlib; p = pathlib.Path.home() / 'AppData/Local/ms-playwright/chromium-1208'; exit(0 if p.exists() else 1)" >nul 2>&1
if errorlevel 1 (
    echo   Chromium no encontrado. Instalando...
    python -m playwright install chromium
    if errorlevel 1 (
        echo [ERROR] No se pudo instalar Chromium. Ejecuta manualmente:
        echo         python -m playwright install chromium
        pause
        exit /b 1
    )
) else (
    echo   Chromium OK.
)
echo.

:: ---------------------------------------------------------------------------
:: Ejecutar build.py
:: ---------------------------------------------------------------------------
echo [3/3] Compilando la aplicacion...
echo.

python build.py
if errorlevel 1 (
    echo.
    echo [ERROR] La compilacion fallo. Revisa los mensajes anteriores.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo   Build completado correctamente.
echo   El ejecutable se encuentra en:
echo     dist\FormateadorMD\FormateadorMD.exe
echo ============================================================
echo.
pause
