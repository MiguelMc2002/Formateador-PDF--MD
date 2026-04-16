"""
tests/test_converter.py — Tests unitarios e integración para src/converter.py
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from src.converter import (
    _MERMAID_RE,
    _build_html,
    _process_mermaid_blocks,
    convert_md_to_pdf,
)


# ---------------------------------------------------------------------------
# 1. Detección de bloques Mermaid con regex
# ---------------------------------------------------------------------------

class TestMermaidRegex:
    def test_detecta_un_bloque(self):
        md = "Texto\n```mermaid\nflowchart LR\n  A --> B\n```\nMás texto"
        matches = list(_MERMAID_RE.finditer(md))
        assert len(matches) == 1
        assert "flowchart LR" in matches[0].group(1)

    def test_detecta_multiples_bloques(self):
        md = (
            "```mermaid\nflowchart LR\n  A --> B\n```\n"
            "Texto intermedio\n"
            "```mermaid\nsequenceDiagram\n  A->>B: hola\n```"
        )
        matches = list(_MERMAID_RE.finditer(md))
        assert len(matches) == 2

    def test_no_detecta_bloque_sin_mermaid(self):
        md = "```python\nprint('hola')\n```"
        matches = list(_MERMAID_RE.finditer(md))
        assert len(matches) == 0

    def test_no_detecta_bloque_vacio(self):
        md = "Sin bloques de código"
        matches = list(_MERMAID_RE.finditer(md))
        assert len(matches) == 0

    def test_captura_definicion_correctamente(self):
        definition = "erDiagram\n  CLIENTE ||--o{ PEDIDO : realiza"
        md = f"```mermaid\n{definition}\n```"
        matches = list(_MERMAID_RE.finditer(md))
        assert len(matches) == 1
        assert matches[0].group(1).strip() == definition


# ---------------------------------------------------------------------------
# 2. _build_html genera HTML válido con el contenido esperado
# ---------------------------------------------------------------------------

class TestBuildHtml:
    def test_contiene_doctype(self):
        html = _build_html("<p>Hola</p>")
        assert html.startswith("<!DOCTYPE html>")

    def test_contiene_body_html(self):
        body = "<h1>Título</h1><p>Párrafo</p>"
        html = _build_html(body)
        assert body in html

    def test_contiene_titulo(self):
        html = _build_html("<p>x</p>", title="Mi Documento")
        assert "<title>Mi Documento</title>" in html

    def test_contiene_charset_utf8(self):
        html = _build_html("<p>x</p>")
        assert 'charset="utf-8"' in html

    def test_contiene_etiqueta_style(self):
        html = _build_html("<p>x</p>")
        assert "<style>" in html


# ---------------------------------------------------------------------------
# 3. _process_mermaid_blocks sustituye bloques por <img> (render mockeado)
# ---------------------------------------------------------------------------

class TestProcessMermaidBlocks:
    def _fake_png(self) -> bytes:
        # PNG mínimo válido de 1x1 px (cabecera + IDAT vacío)
        return (
            b"\x89PNG\r\n\x1a\n"
            b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx"
            b"\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd4n\x00"
            b"\x00\x00\x00IEND\xaeB`\x82"
        )

    def test_bloque_mermaid_sustituido_por_img(self):
        md = "Texto\n```mermaid\nflowchart LR\n  A --> B\n```\nFin"
        with patch("src.converter._render_mermaid_to_png", return_value=self._fake_png()):
            result = _process_mermaid_blocks(md, on_progress=None)
        assert "```mermaid" not in result
        assert '<img' in result
        assert 'data:image/png;base64,' in result

    def test_md_sin_mermaid_no_cambia(self):
        md = "# Título\n\nPárrafo sin diagramas."
        result = _process_mermaid_blocks(md, on_progress=None)
        assert result == md

    def test_multiples_bloques_sustituidos(self):
        md = (
            "```mermaid\nflowchart LR\n  A-->B\n```\n"
            "Intermedio\n"
            "```mermaid\nsequenceDiagram\n  A->>B: ok\n```"
        )
        with patch("src.converter._render_mermaid_to_png", return_value=self._fake_png()):
            result = _process_mermaid_blocks(md, on_progress=None)
        assert result.count('<img') == 2
        assert "```mermaid" not in result

    def test_on_progress_llamado_por_cada_bloque(self):
        md = (
            "```mermaid\nflowchart LR\n  A-->B\n```\n"
            "```mermaid\nsequenceDiagram\n  A->>B: ok\n```"
        )
        mensajes: list[str] = []
        with patch("src.converter._render_mermaid_to_png", return_value=self._fake_png()):
            _process_mermaid_blocks(md, on_progress=mensajes.append)
        assert len(mensajes) == 2

    def test_error_render_deja_bloque_codigo(self):
        md = "```mermaid\nflowchart LR\n  A-->B\n```"
        with patch("src.converter._render_mermaid_to_png", side_effect=RuntimeError("fallo")):
            result = _process_mermaid_blocks(md, on_progress=None)
        assert "mermaid render error" in result
        assert '<img' not in result


# ---------------------------------------------------------------------------
# 4. convert_md_to_pdf — FileNotFoundError para archivo inexistente
# ---------------------------------------------------------------------------

class TestConvertMdToPdfErrors:
    def test_archivo_inexistente_lanza_filenotfounderror(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError):
            convert_md_to_pdf(tmp_path / "no_existe.md")


# ---------------------------------------------------------------------------
# 5. convert_md_to_pdf — integración: genera PDF real (sin Mermaid)
# ---------------------------------------------------------------------------

class TestConvertMdToPdfIntegration:
    """
    Test de integración que lanza Playwright + Chromium.
    Requiere que el entorno tenga los navegadores instalados
    (`playwright install chromium`).
    """

    def test_genera_pdf_en_disco(self, simple_md: Path, tmp_pdf: Path):
        result = convert_md_to_pdf(simple_md, tmp_pdf)
        assert result == tmp_pdf
        assert tmp_pdf.exists()
        assert tmp_pdf.stat().st_size > 0

    def test_pdf_tiene_cabecera_pdf(self, simple_md: Path, tmp_pdf: Path):
        convert_md_to_pdf(simple_md, tmp_pdf)
        header = tmp_pdf.read_bytes()[:5]
        assert header == b"%PDF-"

    def test_output_path_none_genera_junto_al_md(self, simple_md: Path):
        expected = simple_md.with_suffix(".pdf")
        try:
            result = convert_md_to_pdf(simple_md, output_path=None)
            assert result == expected
            assert expected.exists()
        finally:
            expected.unlink(missing_ok=True)

    def test_crea_directorio_de_salida_si_no_existe(self, simple_md: Path, tmp_path: Path):
        nested = tmp_path / "a" / "b" / "c" / "out.pdf"
        result = convert_md_to_pdf(simple_md, nested)
        assert result.exists()

    def test_on_progress_recibe_mensajes(self, simple_md: Path, tmp_pdf: Path):
        mensajes: list[str] = []
        convert_md_to_pdf(simple_md, tmp_pdf, on_progress=mensajes.append)
        assert len(mensajes) > 0
