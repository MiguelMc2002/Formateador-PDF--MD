"""
build.py — Genera el ejecutable de la aplicación con PyInstaller.

Uso:
    python build.py

Qué hace:
    1. Localiza el driver de Playwright (node.exe + cli.js) y la carpeta
       de Chromium instalada por 'playwright install chromium'.
    2. Genera un runtime hook que, al arrancar el exe, apunta
       PLAYWRIGHT_BROWSERS_PATH a la carpeta de navegadores empaquetada.
    3. Llama a PyInstaller con todas las opciones necesarias para producir
       una carpeta instalable en dist/FormateadorMD/.
    4. El ejecutable no muestra consola (--windowed) y arranca la GUI
       directamente.

Requisitos previos:
    pip install pyinstaller
    playwright install chromium
"""

from __future__ import annotations

import os
import pathlib
import platform
import shutil
import subprocess
import sys
import textwrap


# ---------------------------------------------------------------------------
# Helpers de localización
# ---------------------------------------------------------------------------

def find_playwright_driver() -> pathlib.Path:
    """Devuelve la carpeta del driver de Playwright (contiene node.exe)."""
    import playwright._impl._driver as d
    exe = pathlib.Path(d.compute_driver_executable()[0])
    driver_dir = exe.parent
    if not driver_dir.exists():
        sys.exit(f"[ERROR] No se encontró el driver de Playwright en: {driver_dir}")
    return driver_dir


def find_chromium_dir() -> pathlib.Path:
    """
    Devuelve la carpeta raíz de ms-playwright (contiene chromium-XXXX/).
    Busca en las ubicaciones estándar según el SO.
    """
    candidates: list[pathlib.Path] = []

    env_path = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if env_path:
        candidates.append(pathlib.Path(env_path))

    home = pathlib.Path.home()
    if platform.system() == "Windows":
        local = pathlib.Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local"))
        candidates += [
            local / "ms-playwright",
            home / "AppData/Roaming/ms-playwright",
        ]
    elif platform.system() == "Darwin":
        candidates.append(home / "Library/Caches/ms-playwright")
    else:
        candidates += [
            home / ".cache/ms-playwright",
            pathlib.Path("/root/.cache/ms-playwright"),
        ]

    for c in candidates:
        if c.exists():
            # Verificar que hay al menos una carpeta de chromium
            chromium_dirs = [d for d in c.iterdir() if d.is_dir() and d.name.startswith("chromium")]
            if chromium_dirs:
                print(f"  Chromium encontrado en: {c}")
                return c

    sys.exit(
        "[ERROR] No se encontró la instalación de Chromium de Playwright.\n"
        "        Ejecuta: playwright install chromium"
    )


# ---------------------------------------------------------------------------
# Runtime hook
# ---------------------------------------------------------------------------

HOOK_DIR  = pathlib.Path(__file__).parent / "_pyinstaller_hooks"
HOOK_FILE = HOOK_DIR / "hook_playwright_browsers.py"

HOOK_CODE = textwrap.dedent("""\
    # Runtime hook generado por build.py
    # Apunta Playwright al Chromium empaquetado dentro del bundle.
    import os
    import sys

    _base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    _browsers = os.path.join(_base, "ms-playwright")
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", _browsers)
""")


def write_runtime_hook() -> pathlib.Path:
    HOOK_DIR.mkdir(exist_ok=True)
    HOOK_FILE.write_text(HOOK_CODE, encoding="utf-8")
    print(f"  Runtime hook escrito en: {HOOK_FILE}")
    return HOOK_FILE


# ---------------------------------------------------------------------------
# Construcción con PyInstaller
# ---------------------------------------------------------------------------

APP_NAME   = "FormateadorMD"
ENTRY      = pathlib.Path(__file__).parent / "main.py"
DIST_DIR   = pathlib.Path(__file__).parent / "dist"
BUILD_DIR  = pathlib.Path(__file__).parent / "build"
ICON_PATH  = pathlib.Path(__file__).parent / "icon.ico"   # opcional


def build(driver_dir: pathlib.Path, browsers_root: pathlib.Path) -> None:
    sep = ";" if platform.system() == "Windows" else ":"

    # Rutas de datos a incluir
    add_data: list[str] = [
        # Driver de Playwright (node.exe + package/)
        f"{driver_dir}{sep}playwright/driver",
        # Navegadores (chromium-XXXX/, etc.)
        f"{browsers_root}{sep}ms-playwright",
        # Código fuente del paquete src/
        f"{pathlib.Path(__file__).parent / 'src'}{sep}src",
    ]

    cmd = [
        sys.executable, "-m", "PyInstaller",
        str(ENTRY),
        "--name", APP_NAME,
        "--windowed",           # Sin consola
        "--onedir",             # Carpeta (no .exe único) — Chromium es demasiado grande
        "--noconfirm",          # Sobreescribir sin preguntar
        "--clean",              # Limpiar caché de build
        f"--distpath={DIST_DIR}",
        f"--workpath={BUILD_DIR}",
        f"--runtime-hook={HOOK_FILE}",
        # Imports ocultos que PyInstaller no detecta automáticamente
        "--hidden-import=playwright",
        "--hidden-import=playwright.sync_api",
        "--hidden-import=playwright._impl._driver",
        "--hidden-import=mistune",
        "--hidden-import=pypdf",
        "--hidden-import=customtkinter",
        "--hidden-import=src.converter",
        "--hidden-import=src.merger",
        "--hidden-import=src.gui",
        # Excluir módulos pesados que no se usan
        "--exclude-module=matplotlib",
        "--exclude-module=numpy",
        "--exclude-module=scipy",
        "--exclude-module=PIL",
        "--exclude-module=tkinter.test",
    ]

    for data in add_data:
        cmd += ["--add-data", data]

    if ICON_PATH.exists():
        cmd += ["--icon", str(ICON_PATH)]

    print("\n  Ejecutando PyInstaller…")
    print("  " + " ".join(str(a) for a in cmd[:6]) + " …\n")

    result = subprocess.run(cmd, cwd=pathlib.Path(__file__).parent)
    if result.returncode != 0:
        sys.exit(f"\n[ERROR] PyInstaller terminó con código {result.returncode}")


# ---------------------------------------------------------------------------
# Limpieza post-build
# ---------------------------------------------------------------------------

def cleanup_hook_dir() -> None:
    if HOOK_DIR.exists():
        shutil.rmtree(HOOK_DIR)


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print(f"  Build: {APP_NAME}")
    print("=" * 60)

    print("\n[1/4] Verificando PyInstaller…")
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("  PyInstaller no encontrado. Instalando…")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)

    print("\n[2/4] Localizando Playwright driver y Chromium…")
    driver_dir    = find_playwright_driver()
    browsers_root = find_chromium_dir()
    print(f"  Driver:   {driver_dir}")
    print(f"  Browsers: {browsers_root}")

    print("\n[3/4] Generando runtime hook…")
    write_runtime_hook()

    print("\n[4/4] Compilando con PyInstaller…")
    try:
        build(driver_dir, browsers_root)
    finally:
        cleanup_hook_dir()

    out = DIST_DIR / APP_NAME
    print("\n" + "=" * 60)
    if out.exists():
        print(f"  ✓ Build completado: {out}")
        print(f"    Ejecutable: {out / (APP_NAME + ('.exe' if platform.system() == 'Windows' else ''))}")
    else:
        print("  ✗ Build completado pero no se encontró la carpeta de salida.")
    print("=" * 60)


if __name__ == "__main__":
    main()
