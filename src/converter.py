"""
converter.py — Convierte archivos Markdown a PDF.

Flujo:
1. Lee el .md y extrae bloques ```mermaid ... ``` con regex.
2. Renderiza cada diagrama a PNG usando Playwright + Chromium headless
   (carga mermaid.js desde cdn.jsdelivr.net).
3. Incrusta los PNG como data-URI base64 en el HTML generado por mistune.
4. Convierte el HTML final a PDF con Playwright usando page.pdf() en formato A4.
"""

from __future__ import annotations

import base64
import re
import tempfile
from pathlib import Path
from typing import Callable, Optional

import mistune

# ---------------------------------------------------------------------------
# CSS profesional
# ---------------------------------------------------------------------------
_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=Fira+Code:wght@400;500&display=swap');

*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

body {
    font-family: 'Inter', 'Segoe UI', Arial, sans-serif;
    font-size: 11pt;
    line-height: 1.7;
    color: #1a2332;
    background: #ffffff;
    padding: 40px 52px;
    max-width: 900px;
    margin: 0 auto;
}

h1, h2, h3, h4, h5, h6 {
    font-weight: 700;
    color: #0d2b52;
    margin-top: 1.6em;
    margin-bottom: 0.5em;
    line-height: 1.25;
}
h1 { font-size: 2em;   border-bottom: 3px solid #1a56db; padding-bottom: 0.3em; }
h2 { font-size: 1.5em; border-bottom: 1px solid #c5d5f0; padding-bottom: 0.25em; }
h3 { font-size: 1.2em; color: #1a56db; }
h4 { font-size: 1.05em; }

p { margin-bottom: 0.9em; }

a { color: #1a56db; text-decoration: underline; }

ul, ol {
    margin: 0.5em 0 0.9em 1.6em;
}
li { margin-bottom: 0.3em; }

/* Código en línea */
code {
    font-family: 'Fira Code', 'Consolas', monospace;
    font-size: 0.88em;
    background: #eef2fb;
    color: #0d2b52;
    padding: 0.15em 0.4em;
    border-radius: 3px;
    border: 1px solid #c5d5f0;
}

/* Bloque de código */
pre {
    background: #0d1b2e;
    color: #e8edf5;
    border-left: 4px solid #1a56db;
    border-radius: 6px;
    padding: 1em 1.2em;
    overflow-x: auto;
    margin: 1em 0 1.2em;
    font-size: 0.87em;
    line-height: 1.5;
}
pre code {
    background: transparent;
    color: inherit;
    padding: 0;
    border: none;
    border-radius: 0;
    font-size: inherit;
}

/* Blockquote */
blockquote {
    border-left: 4px solid #1a56db;
    background: #f0f5ff;
    color: #334e78;
    margin: 1em 0;
    padding: 0.7em 1.2em;
    border-radius: 0 6px 6px 0;
    font-style: italic;
}
blockquote p { margin-bottom: 0; }

/* Tablas */
table {
    width: 100%;
    border-collapse: collapse;
    margin: 1em 0 1.4em;
    font-size: 0.93em;
}
thead {
    background: #0d2b52;
    color: #ffffff;
}
th {
    padding: 0.6em 0.9em;
    text-align: left;
    font-weight: 600;
}
td {
    padding: 0.5em 0.9em;
    border-bottom: 1px solid #d4e0f5;
    vertical-align: top;
}
tr:nth-child(even) td { background: #f5f8ff; }

/* Línea horizontal */
hr {
    border: none;
    border-top: 2px solid #c5d5f0;
    margin: 1.5em 0;
}

/* Imágenes (incluye diagramas mermaid) */
img {
    max-width: 100%;
    height: auto;
    display: block;
    margin: 1em auto;
    border-radius: 4px;
}

/* Diagrama mermaid envuelto */
.mermaid-diagram {
    text-align: center;
    margin: 1.4em 0;
    padding: 0.5em;
    background: #f8faff;
    border: 1px solid #c5d5f0;
    border-radius: 8px;
    page-break-inside: avoid;
}
"""

# ---------------------------------------------------------------------------
# Regex para bloques mermaid
# ---------------------------------------------------------------------------
_MERMAID_RE = re.compile(
    r"```mermaid\s*\n(.*?)```",
    re.DOTALL | re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# HTML de la página Mermaid (Playwright la carga y renderiza)
# ---------------------------------------------------------------------------
_MERMAID_PAGE_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
<style>
  body {{ margin: 0; padding: 16px; background: #f8faff; }}
  .mermaid {{ display: inline-block; }}
</style>
</head>
<body>
<div class="mermaid">{definition}</div>
<script>
  mermaid.initialize({{ startOnLoad: true, theme: 'default' }});
</script>
</body>
</html>
"""


def _render_mermaid_to_png(definition: str) -> bytes:
    """Renderiza una definición mermaid a bytes PNG usando Playwright."""
    from playwright.sync_api import sync_playwright

    html_content = _MERMAID_PAGE_TEMPLATE.format(
        definition=definition.replace("{", "{{").replace("}", "}}").replace(
            "{{", "{"
        ).replace("}}", "}")
    )

    # Re-format correctly without double-escaping
    html_content = _MERMAID_PAGE_TEMPLATE.replace("{definition}", definition)

    _PADDING = 40

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        # 1. Viewport inicial amplio para que el SVG pueda desplegarse sin restricciones
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.set_content(html_content, wait_until="networkidle")
        # 2. Esperar a que mermaid termine de renderizar
        page.wait_for_timeout(1500)

        # 3. Obtener dimensiones reales del SVG via JavaScript
        dims = page.evaluate("""() => {
            const svg = document.querySelector('.mermaid svg');
            if (!svg) return null;
            const rect = svg.getBoundingClientRect();
            return { width: rect.width, height: rect.height };
        }""")

        if dims and dims["width"] > 0 and dims["height"] > 0:
            # 4. Redimensionar viewport al tamaño exacto del SVG + padding
            vw = max(1, int(dims["width"]) + _PADDING)
            vh = max(1, int(dims["height"]) + _PADDING)
            page.set_viewport_size({"width": vw, "height": vh})
            # Breve pausa para que el navegador aplique el nuevo layout
            page.wait_for_timeout(200)

        # 5. Captura de página completa
        png_bytes = page.screenshot(full_page=True)
        browser.close()
    return png_bytes


def _png_to_data_uri(png_bytes: bytes) -> str:
    encoded = base64.b64encode(png_bytes).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _process_mermaid_blocks(
    md_text: str,
    on_progress: Optional[Callable[[str], None]],
) -> str:
    """
    Sustituye cada bloque ```mermaid...``` por una etiqueta <img> con
    el diagrama renderizado en base64.
    """
    matches = list(_MERMAID_RE.finditer(md_text))
    if not matches:
        return md_text

    result = md_text
    offset = 0

    for i, match in enumerate(matches, start=1):
        if on_progress:
            on_progress(f"Renderizando diagrama Mermaid {i}/{len(matches)}…")

        definition = match.group(1).strip()
        try:
            png_bytes = _render_mermaid_to_png(definition)
            data_uri = _png_to_data_uri(png_bytes)
            replacement = (
                f'\n<div class="mermaid-diagram">'
                f'<img src="{data_uri}" alt="Diagrama Mermaid" />'
                f"</div>\n"
            )
        except Exception as exc:  # noqa: BLE001
            # Si falla el render, deja un bloque de código normal
            replacement = f"\n```\n{definition}\n```\n<!-- mermaid render error: {exc} -->\n"

        start = match.start() + offset
        end = match.end() + offset
        result = result[:start] + replacement + result[end:]
        offset += len(replacement) - (match.end() - match.start())

    return result


def _build_html(body_html: str, title: str = "Documento") -> str:
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <title>{title}</title>
  <style>{_CSS}</style>
</head>
<body>
{body_html}
</body>
</html>"""


def convert_md_to_pdf(
    input_path: str | Path,
    output_path: Optional[str | Path] = None,
    on_progress: Optional[Callable[[str], None]] = None,
) -> Path:
    """
    Convierte un archivo Markdown a PDF.

    Args:
        input_path:   Ruta al archivo .md de entrada.
        output_path:  Ruta del PDF de salida. Si es None, se genera junto
                      al archivo de entrada con la misma raíz y extensión .pdf.
        on_progress:  Callback opcional que recibe mensajes de progreso.

    Returns:
        Path del archivo PDF generado.
    """
    input_path = Path(input_path)
    if not input_path.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {input_path}")

    if output_path is None:
        output_path = input_path.with_suffix(".pdf")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if on_progress:
        on_progress(f"Leyendo {input_path.name}…")

    md_text = input_path.read_text(encoding="utf-8")

    # 1. Procesar diagramas mermaid
    md_text = _process_mermaid_blocks(md_text, on_progress)

    # 2. Convertir Markdown → HTML con mistune
    if on_progress:
        on_progress("Convirtiendo Markdown a HTML…")

    renderer = mistune.HTMLRenderer(escape=False)
    markdown = mistune.create_markdown(
        renderer=renderer,
        plugins=["table", "strikethrough", "footnotes", "task_lists"],
    )
    body_html = markdown(md_text)

    full_html = _build_html(body_html, title=input_path.stem)

    # 3. HTML → PDF con Playwright
    if on_progress:
        on_progress("Generando PDF con Playwright…")

    from playwright.sync_api import sync_playwright

    with tempfile.NamedTemporaryFile(
        suffix=".html", delete=False, mode="w", encoding="utf-8"
    ) as tmp:
        tmp.write(full_html)
        tmp_path = Path(tmp.name)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(tmp_path.as_uri(), wait_until="networkidle")
            page.pdf(
                path=str(output_path),
                format="A4",
                margin={"top": "20mm", "bottom": "20mm", "left": "18mm", "right": "18mm"},
                print_background=True,
            )
            browser.close()
    finally:
        tmp_path.unlink(missing_ok=True)

    if on_progress:
        on_progress(f"PDF generado: {output_path}")

    return output_path
