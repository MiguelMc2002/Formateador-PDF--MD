"""
conftest.py — Fixtures de pytest reutilizables para la suite de tests.
"""

from __future__ import annotations

from pathlib import Path

import pypdf
import pytest


# ---------------------------------------------------------------------------
# Rutas base
# ---------------------------------------------------------------------------

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def simple_md() -> Path:
    """Ruta al archivo Markdown de prueba sin diagramas Mermaid."""
    return FIXTURES_DIR / "simple.md"


@pytest.fixture
def tmp_pdf(tmp_path: Path) -> Path:
    """Ruta de salida para un PDF temporal (el archivo no existe aún)."""
    return tmp_path / "output.pdf"


@pytest.fixture
def minimal_pdf_factory(tmp_path: Path):
    """
    Factoría que crea PDFs mínimos válidos en disco y devuelve sus rutas.

    Uso:
        def test_algo(minimal_pdf_factory):
            p1, p2 = minimal_pdf_factory(2)
    """
    def _factory(count: int = 1, pages_each: int = 1) -> list[Path]:
        paths = []
        for i in range(count):
            pdf_path = tmp_path / f"minimal_{i}.pdf"
            writer = pypdf.PdfWriter()
            for _ in range(pages_each):
                writer.add_blank_page(width=595, height=842)  # A4 en puntos
            with open(pdf_path, "wb") as fh:
                writer.write(fh)
            paths.append(pdf_path)
        return paths

    return _factory
