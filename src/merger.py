"""
merger.py — Fusiona múltiples archivos PDF en uno solo usando pypdf.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Iterable, Optional, Union

import pypdf


def merge_pdfs(
    input_paths: Iterable[Union[str, Path]],
    output_path: Union[str, Path],
    on_progress: Optional[Callable[[str], None]] = None,
) -> Path:
    """
    Combina varios PDFs en un único archivo.

    Args:
        input_paths:  Secuencia de rutas a los PDFs que se van a combinar
                      (en el orden en que deben aparecer).
        output_path:  Ruta del PDF de salida.
        on_progress:  Callback opcional que recibe mensajes de progreso.

    Returns:
        Path del archivo PDF combinado.
    """
    paths = [Path(p) for p in input_paths]
    if not paths:
        raise ValueError("Debes proporcionar al menos un PDF de entrada.")

    for p in paths:
        if not p.exists():
            raise FileNotFoundError(f"No se encontró el archivo: {p}")
        if p.suffix.lower() != ".pdf":
            raise ValueError(f"El archivo no es un PDF: {p}")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    writer = pypdf.PdfWriter()

    for i, path in enumerate(paths, start=1):
        if on_progress:
            on_progress(f"Añadiendo {path.name} ({i}/{len(paths)})…")
        reader = pypdf.PdfReader(str(path))
        for page in reader.pages:
            writer.add_page(page)

    if on_progress:
        on_progress(f"Escribiendo PDF combinado en {output_path}…")

    with open(output_path, "wb") as fh:
        writer.write(fh)

    if on_progress:
        on_progress(f"PDF combinado generado: {output_path}")

    return output_path
