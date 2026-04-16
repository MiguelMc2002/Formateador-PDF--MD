"""
main.py — CLI para convertir Markdown a PDF y fusionar PDFs.

Subcomandos:
  convert   Convierte uno o varios archivos .md a PDF.
  merge     Combina varios archivos PDF en uno solo.
  combine   Convierte y fusiona una lista mixta de .md y .pdf en un único PDF.

Ejemplos:
  python main.py convert documento.md
  python main.py convert *.md --output-dir ./salida
  python main.py merge a.pdf b.pdf c.pdf -o combinado.pdf
  python main.py combine intro.md cap1.pdf cap2.md --output informe.pdf
  python main.py combine *.md *.pdf --output final.pdf --keep-pdfs
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path


def _progress(msg: str) -> None:
    print(f"  → {msg}")


def _validate_extensions(files: list[Path], allowed: tuple[str, ...]) -> bool:
    """
    Comprueba que todos los archivos tienen una extensión permitida.
    Imprime un mensaje de error claro por cada archivo inválido y devuelve
    False si hay alguno, True si todos son válidos.
    """
    expected = " o ".join(allowed)
    ok = True
    for f in files:
        if f.suffix.lower() not in allowed:
            print(
                f"[ERROR] Extensión no válida en '{f}' "
                f"(se esperaba {expected}, se recibió '{f.suffix or '(sin extensión)'}')",
                file=sys.stderr,
            )
            ok = False
    return ok


# ---------------------------------------------------------------------------
# Subcomando: convert
# ---------------------------------------------------------------------------

def cmd_convert(args: argparse.Namespace) -> int:
    from src.converter import convert_md_to_pdf

    input_files = [Path(p) for p in args.input]
    errors = 0

    if not _validate_extensions(input_files, (".md",)):
        return 1

    output_dir = Path(args.output_dir) if args.output_dir else Path("output")
    output_dir.mkdir(parents=True, exist_ok=True)

    for md_path in input_files:
        if not md_path.exists():
            print(f"[ERROR] No se encontró el archivo: {md_path}", file=sys.stderr)
            errors += 1
            continue

        out_path = output_dir / md_path.with_suffix(".pdf").name

        print(f"\n[Convirtiendo] {md_path}")
        try:
            result = convert_md_to_pdf(md_path, out_path, on_progress=_progress)
            print(f"[OK] {result}")
        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] {exc}", file=sys.stderr)
            errors += 1

    return 1 if errors else 0


# ---------------------------------------------------------------------------
# Subcomando: merge
# ---------------------------------------------------------------------------

def cmd_merge(args: argparse.Namespace) -> int:
    from src.merger import merge_pdfs

    input_files = [Path(p) for p in args.input]
    output_path = Path(args.output)

    if not _validate_extensions(input_files, (".pdf",)):
        return 1

    print(f"\n[Fusionando {len(input_files)} PDFs → {output_path}]")
    try:
        result = merge_pdfs(input_files, output_path, on_progress=_progress)
        print(f"[OK] {result}")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


# ---------------------------------------------------------------------------
# Subcomando: combine
# ---------------------------------------------------------------------------

def cmd_combine(args: argparse.Namespace) -> int:
    from src.converter import convert_md_to_pdf
    from src.merger import merge_pdfs

    input_files = [Path(p) for p in args.input]
    output_path = Path(args.output)

    if not _validate_extensions(input_files, (".md", ".pdf")):
        return 1

    # Validar que todos los archivos existen antes de empezar
    for f in input_files:
        if not f.exists():
            print(f"[ERROR] No se encontró el archivo: {f}", file=sys.stderr)
            return 1

    # Directorio para los PDFs intermedios generados desde .md
    use_temp_dir = args.output_dir is None
    if use_temp_dir:
        tmp_dir_obj = tempfile.TemporaryDirectory()
        intermediate_dir = Path(tmp_dir_obj.name)
    else:
        intermediate_dir = Path(args.output_dir)
        intermediate_dir.mkdir(parents=True, exist_ok=True)
        tmp_dir_obj = None

    converted_paths: list[Path] = []  # PDFs intermedios a limpiar si no --keep-pdfs

    try:
        pdf_list: list[Path] = []

        for f in input_files:
            if f.suffix.lower() == ".pdf":
                pdf_list.append(f)
            else:
                out_pdf = intermediate_dir / f.with_suffix(".pdf").name
                print(f"\n[Convirtiendo] {f}")
                try:
                    result = convert_md_to_pdf(f, out_pdf, on_progress=_progress)
                    print(f"[OK] {result}")
                    pdf_list.append(result)
                    converted_paths.append(result)
                except Exception as exc:  # noqa: BLE001
                    print(f"[ERROR] al convertir {f}: {exc}", file=sys.stderr)
                    return 1

        print(f"\n[Fusionando {len(pdf_list)} PDFs → {output_path}]")
        try:
            result = merge_pdfs(pdf_list, output_path, on_progress=_progress)
            print(f"[OK] {result}")
        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] al fusionar: {exc}", file=sys.stderr)
            return 1

    finally:
        if tmp_dir_obj is not None:
            tmp_dir_obj.cleanup()
        elif not args.keep_pdfs:
            for p in converted_paths:
                p.unlink(missing_ok=True)

    return 0


# ---------------------------------------------------------------------------
# Parser principal
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="formateador",
        description="Herramienta para convertir Markdown a PDF y fusionar PDFs.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # --- convert ---
    p_convert = subparsers.add_parser(
        "convert",
        help="Convierte uno o varios archivos .md a PDF.",
        description="Convierte archivos Markdown (.md) a PDF. Los diagramas "
                    "Mermaid se renderizan automáticamente.",
    )
    p_convert.add_argument(
        "input",
        nargs="+",
        metavar="ARCHIVO.md",
        help="Archivo(s) Markdown de entrada.",
    )
    p_convert.add_argument(
        "--output-dir", "-d",
        metavar="DIRECTORIO",
        default=None,
        help="Directorio de salida para los PDFs generados. "
             "Por defecto, el PDF se crea junto al .md original.",
    )

    # --- combine ---
    p_combine = subparsers.add_parser(
        "combine",
        help="Convierte y fusiona una lista mixta de .md y .pdf en un único PDF.",
        description="Convierte los .md a PDF y los fusiona junto a los .pdf "
                    "indicados, respetando el orden de la lista.",
    )
    p_combine.add_argument(
        "input",
        nargs="+",
        metavar="ARCHIVO",
        help="Archivos de entrada (.md y/o .pdf, en orden).",
    )
    p_combine.add_argument(
        "--output", "-o",
        metavar="SALIDA.pdf",
        required=True,
        help="Ruta del PDF final combinado.",
    )
    p_combine.add_argument(
        "--output-dir", "-d",
        metavar="DIRECTORIO",
        default=None,
        help="Directorio donde guardar los PDFs intermedios generados desde .md. "
             "Por defecto se usa un directorio temporal que se elimina al terminar.",
    )
    p_combine.add_argument(
        "--keep-pdfs",
        action="store_true",
        default=False,
        help="No eliminar los PDFs intermedios generados desde .md al terminar "
             "(solo tiene efecto cuando se usa --output-dir).",
    )

    # --- merge ---
    p_merge = subparsers.add_parser(
        "merge",
        help="Combina varios archivos PDF en uno solo.",
        description="Fusiona múltiples PDFs en el orden indicado.",
    )
    p_merge.add_argument(
        "input",
        nargs="+",
        metavar="ARCHIVO.pdf",
        help="Archivos PDF a combinar (en orden).",
    )
    p_merge.add_argument(
        "--output", "-o",
        metavar="SALIDA.pdf",
        default="combinado.pdf",
        help="Ruta del PDF resultante (por defecto: combinado.pdf).",
    )

    return parser


def main() -> None:
    # Sin argumentos → GUI
    if len(sys.argv) == 1:
        from src.gui import run
        run()
        return

    parser = build_parser()
    args = parser.parse_args()

    if args.command == "convert":
        sys.exit(cmd_convert(args))
    elif args.command == "merge":
        sys.exit(cmd_merge(args))
    elif args.command == "combine":
        sys.exit(cmd_combine(args))
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
