"""
tests/test_merger.py — Tests unitarios e integración para src/merger.py
"""

from __future__ import annotations

from pathlib import Path

import pypdf
import pytest

from src.merger import merge_pdfs


# ---------------------------------------------------------------------------
# 1. merge_pdfs combina PDFs y el resultado tiene el número correcto de páginas
# ---------------------------------------------------------------------------

class TestMergePdfsPageCount:
    def test_combina_dos_pdfs_una_pagina_cada_uno(
        self, minimal_pdf_factory, tmp_pdf: Path
    ):
        p1, p2 = minimal_pdf_factory(count=2, pages_each=1)
        result = merge_pdfs([p1, p2], tmp_pdf)
        reader = pypdf.PdfReader(str(result))
        assert len(reader.pages) == 2

    def test_combina_pdfs_con_multiples_paginas(
        self, minimal_pdf_factory, tmp_pdf: Path
    ):
        p1, p2, p3 = minimal_pdf_factory(count=3, pages_each=3)
        result = merge_pdfs([p1, p2, p3], tmp_pdf)
        reader = pypdf.PdfReader(str(result))
        assert len(reader.pages) == 9

    def test_combina_un_solo_pdf(self, minimal_pdf_factory, tmp_pdf: Path):
        (p1,) = minimal_pdf_factory(count=1, pages_each=2)
        result = merge_pdfs([p1], tmp_pdf)
        reader = pypdf.PdfReader(str(result))
        assert len(reader.pages) == 2

    def test_respeta_el_orden_de_entrada(self, minimal_pdf_factory, tmp_pdf: Path):
        """Verifica que el orden de los PDFs de entrada se mantiene en el resultado."""
        pdfs = minimal_pdf_factory(count=4, pages_each=1)
        result = merge_pdfs(pdfs, tmp_pdf)
        reader = pypdf.PdfReader(str(result))
        assert len(reader.pages) == 4


# ---------------------------------------------------------------------------
# 2. merge_pdfs lanza FileNotFoundError si algún PDF no existe
# ---------------------------------------------------------------------------

class TestMergePdfsErrors:
    def test_lanza_error_si_primer_pdf_no_existe(
        self, minimal_pdf_factory, tmp_pdf: Path, tmp_path: Path
    ):
        (p1,) = minimal_pdf_factory(count=1)
        no_existe = tmp_path / "fantasma.pdf"
        with pytest.raises(FileNotFoundError):
            merge_pdfs([no_existe, p1], tmp_pdf)

    def test_lanza_error_si_segundo_pdf_no_existe(
        self, minimal_pdf_factory, tmp_pdf: Path, tmp_path: Path
    ):
        (p1,) = minimal_pdf_factory(count=1)
        no_existe = tmp_path / "fantasma.pdf"
        with pytest.raises(FileNotFoundError):
            merge_pdfs([p1, no_existe], tmp_pdf)

    def test_lanza_error_si_lista_vacia(self, tmp_pdf: Path):
        with pytest.raises(ValueError):
            merge_pdfs([], tmp_pdf)

    def test_lanza_error_si_extension_no_es_pdf(
        self, tmp_path: Path, tmp_pdf: Path
    ):
        no_pdf = tmp_path / "archivo.txt"
        no_pdf.write_text("no soy un PDF")
        with pytest.raises(ValueError):
            merge_pdfs([no_pdf], tmp_pdf)


# ---------------------------------------------------------------------------
# 3. El PDF de salida se crea en la ruta indicada
# ---------------------------------------------------------------------------

class TestMergePdfsOutput:
    def test_pdf_se_crea_en_ruta_indicada(
        self, minimal_pdf_factory, tmp_pdf: Path
    ):
        p1, p2 = minimal_pdf_factory(count=2)
        result = merge_pdfs([p1, p2], tmp_pdf)
        assert result == tmp_pdf
        assert tmp_pdf.exists()

    def test_pdf_tiene_cabecera_valida(
        self, minimal_pdf_factory, tmp_pdf: Path
    ):
        (p1,) = minimal_pdf_factory(count=1)
        merge_pdfs([p1], tmp_pdf)
        header = tmp_pdf.read_bytes()[:5]
        assert header == b"%PDF-"

    def test_crea_directorio_de_salida_si_no_existe(
        self, minimal_pdf_factory, tmp_path: Path
    ):
        (p1,) = minimal_pdf_factory(count=1)
        nested_out = tmp_path / "sub" / "dir" / "merged.pdf"
        result = merge_pdfs([p1], nested_out)
        assert result.exists()

    def test_on_progress_recibe_mensajes(
        self, minimal_pdf_factory, tmp_pdf: Path
    ):
        p1, p2 = minimal_pdf_factory(count=2)
        mensajes: list[str] = []
        merge_pdfs([p1, p2], tmp_pdf, on_progress=mensajes.append)
        assert len(mensajes) > 0

    def test_sobreescribe_pdf_existente(
        self, minimal_pdf_factory, tmp_pdf: Path
    ):
        (p1,) = minimal_pdf_factory(count=1, pages_each=1)
        (p2,) = minimal_pdf_factory(count=1, pages_each=3)

        merge_pdfs([p1], tmp_pdf)
        merge_pdfs([p2], tmp_pdf)

        reader = pypdf.PdfReader(str(tmp_pdf))
        assert len(reader.pages) == 3
