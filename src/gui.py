"""
gui.py — Interfaz gráfica para el formateador MD → PDF.

Dependencias: customtkinter (pip install customtkinter)
"""

from __future__ import annotations

import queue
import tempfile
import threading
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

# ---------------------------------------------------------------------------
# Tema y apariencia
# ---------------------------------------------------------------------------
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# Paleta de colores
_BLUE_DARK  = "#1a56db"
_BLUE_MID   = "#1e40af"
_BG_LOG     = "#0d1b2e"
_FG_LOG     = "#e8edf5"
_GREEN      = "#22c55e"
_RED        = "#ef4444"
_YELLOW     = "#facc15"


# ---------------------------------------------------------------------------
# Ventana principal
# ---------------------------------------------------------------------------

class App(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        self.title("Formateador MD → PDF")
        self.geometry("780x560")
        self.minsize(680, 480)
        self.resizable(True, True)

        self._queue: queue.Queue[str] = queue.Queue()
        self._busy = False

        self._build_ui()
        self._poll_queue()

    # ------------------------------------------------------------------
    # Construcción de la UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        # ---- Encabezado ----
        header = ctk.CTkFrame(self, fg_color=_BLUE_MID, corner_radius=0, height=64)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="Formateador MD → PDF",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#ffffff",
        ).pack(side="left", padx=24, pady=12)

        # ---- Botones principales ----
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=24, pady=(20, 8))

        self._btn_convert = ctk.CTkButton(
            btn_frame,
            text="MD → PDF",
            font=ctk.CTkFont(size=15, weight="bold"),
            height=52,
            corner_radius=10,
            fg_color=_BLUE_DARK,
            hover_color=_BLUE_MID,
            command=self._on_convert,
        )
        self._btn_convert.pack(side="left", expand=True, fill="x", padx=(0, 8))

        self._btn_merge = ctk.CTkButton(
            btn_frame,
            text="Fusionar Documentos",
            font=ctk.CTkFont(size=15, weight="bold"),
            height=52,
            corner_radius=10,
            fg_color="#1e3a5f",
            hover_color="#1e40af",
            command=self._on_merge,
        )
        self._btn_merge.pack(side="left", expand=True, fill="x", padx=(8, 0))

        # ---- Etiqueta de estado ----
        self._status_var = ctk.StringVar(value="Listo.")
        self._status_label = ctk.CTkLabel(
            self,
            textvariable=self._status_var,
            font=ctk.CTkFont(size=12),
            text_color="#94a3b8",
            anchor="w",
        )
        self._status_label.pack(fill="x", padx=26, pady=(0, 4))

        # ---- Área de log ----
        log_frame = ctk.CTkFrame(self, fg_color=_BG_LOG, corner_radius=10)
        log_frame.pack(fill="both", expand=True, padx=24, pady=(0, 8))

        self._log = ctk.CTkTextbox(
            log_frame,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=_BG_LOG,
            text_color=_FG_LOG,
            wrap="word",
            state="disabled",
            corner_radius=10,
        )
        self._log.pack(fill="both", expand=True, padx=4, pady=4)

        # Colores para las etiquetas del log
        self._log._textbox.tag_config("ok",      foreground=_GREEN)
        self._log._textbox.tag_config("error",   foreground=_RED)
        self._log._textbox.tag_config("section", foreground=_YELLOW)
        self._log._textbox.tag_config("info",    foreground="#93c5fd")

        # ---- Botón limpiar log ----
        ctk.CTkButton(
            self,
            text="Limpiar log",
            height=28,
            width=110,
            font=ctk.CTkFont(size=11),
            fg_color="#1e293b",
            hover_color="#334155",
            command=self._clear_log,
        ).pack(side="right", padx=24, pady=(0, 12))

    # ------------------------------------------------------------------
    # Log helpers
    # ------------------------------------------------------------------

    def _log_write(self, text: str, tag: str = "") -> None:
        """Escribe una línea en el área de log (debe llamarse desde el hilo principal)."""
        self._log.configure(state="normal")
        self._log._textbox.insert("end", text + "\n", tag or ())
        self._log._textbox.see("end")
        self._log.configure(state="disabled")

    def _clear_log(self) -> None:
        self._log.configure(state="normal")
        self._log.delete("1.0", "end")
        self._log.configure(state="disabled")
        self._status_var.set("Listo.")

    # ------------------------------------------------------------------
    # Cola de mensajes (comunicación hilo → UI)
    # ------------------------------------------------------------------

    def _poll_queue(self) -> None:
        """Vacía la cola de mensajes pendientes y reprograma el poll."""
        try:
            while True:
                msg = self._queue.get_nowait()
                tag = ""
                if msg.startswith("[OK]"):
                    tag = "ok"
                elif msg.startswith("[ERROR]"):
                    tag = "error"
                elif msg.startswith("==="):
                    tag = "section"
                elif msg.startswith("  →"):
                    tag = "info"
                self._log_write(msg, tag)
                self._status_var.set(msg.strip())
        except queue.Empty:
            pass
        self.after(80, self._poll_queue)

    def _put(self, msg: str) -> None:
        self._queue.put(msg)

    # ------------------------------------------------------------------
    # Control de botones durante operaciones
    # ------------------------------------------------------------------

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        self._btn_convert.configure(state=state)
        self._btn_merge.configure(state=state)

    # ------------------------------------------------------------------
    # Acción: MD → PDF
    # ------------------------------------------------------------------

    def _on_convert(self) -> None:
        if self._busy:
            return

        paths = filedialog.askopenfilenames(
            title="Selecciona archivos Markdown",
            filetypes=[("Markdown", "*.md"), ("Todos los archivos", "*.*")],
        )
        if not paths:
            return

        dest_dir = filedialog.askdirectory(
            title="Selecciona la carpeta de destino para los PDFs",
        )
        if not dest_dir:
            return

        md_paths = [Path(p) for p in paths]
        output_dir = Path(dest_dir)
        self._set_busy(True)
        threading.Thread(
            target=self._run_convert,
            args=(md_paths, output_dir),
            daemon=True,
        ).start()

    def _run_convert(self, md_paths: list[Path], output_dir: Path) -> None:
        from src.converter import convert_md_to_pdf

        self._put(f"\n=== Conversión MD → PDF ({len(md_paths)} archivo(s)) ===")
        self._put(f"  → Destino: {output_dir}")
        output_dir.mkdir(parents=True, exist_ok=True)
        errors = 0

        for md in md_paths:
            self._put(f"\n[Convirtiendo] {md.name}")
            out = output_dir / md.with_suffix(".pdf").name
            try:
                convert_md_to_pdf(md, out, on_progress=self._put)
                self._put(f"[OK] Guardado en: {out}")
            except Exception as exc:  # noqa: BLE001
                self._put(f"[ERROR] {exc}")
                errors += 1

        if errors:
            self._put(f"\n[ERROR] Finalizó con {errors} error(es).")
        else:
            self._put("\n[OK] Todos los archivos convertidos correctamente.")

        self.after(0, lambda: self._set_busy(False))

    # ------------------------------------------------------------------
    # Acción: Fusionar Documentos (combine)
    # ------------------------------------------------------------------

    def _on_merge(self) -> None:
        if self._busy:
            return

        paths = filedialog.askopenfilenames(
            title="Selecciona archivos Markdown y/o PDF (en orden)",
            filetypes=[
                ("Markdown y PDF", "*.md *.pdf"),
                ("Markdown", "*.md"),
                ("PDF", "*.pdf"),
                ("Todos los archivos", "*.*"),
            ],
        )
        if not paths:
            return

        out_path = filedialog.asksaveasfilename(
            title="Guardar PDF combinado como…",
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
            initialfile="combinado.pdf",
        )
        if not out_path:
            return

        input_paths = [Path(p) for p in paths]
        output_path = Path(out_path)

        self._set_busy(True)
        threading.Thread(
            target=self._run_merge,
            args=(input_paths, output_path),
            daemon=True,
        ).start()

    def _run_merge(self, input_paths: list[Path], output_path: Path) -> None:
        from src.converter import convert_md_to_pdf
        from src.merger import merge_pdfs

        self._put(
            f"\n=== Fusionar {len(input_paths)} archivo(s) → {output_path.name} ==="
        )

        pdf_list: list[Path] = []
        converted: list[Path] = []

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)

            for f in input_paths:
                if not f.exists():
                    self._put(f"[ERROR] No se encontró: {f}")
                    self.after(0, lambda: self._set_busy(False))
                    return

                if f.suffix.lower() == ".pdf":
                    pdf_list.append(f)
                else:
                    out_pdf = tmp / f.with_suffix(".pdf").name
                    self._put(f"\n[Convirtiendo] {f.name}")
                    try:
                        result = convert_md_to_pdf(f, out_pdf, on_progress=self._put)
                        pdf_list.append(result)
                        converted.append(result)
                        self._put(f"[OK] {f.name} convertido.")
                    except Exception as exc:  # noqa: BLE001
                        self._put(f"[ERROR] al convertir {f.name}: {exc}")
                        self.after(0, lambda: self._set_busy(False))
                        return

            self._put(f"\n[Fusionando {len(pdf_list)} PDFs…]")
            try:
                merge_pdfs(pdf_list, output_path, on_progress=self._put)
                self._put(f"[OK] PDF combinado guardado en: {output_path}")
            except Exception as exc:  # noqa: BLE001
                self._put(f"[ERROR] al fusionar: {exc}")

        self.after(0, lambda: self._set_busy(False))


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------

def run() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    run()
