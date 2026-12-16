"""Pasa el HTML del informe a PDF con el navegador del equipo."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

_NAVEGADORES = (
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
)


def _navegador() -> Path:
    for candidato in _NAVEGADORES:
        if candidato.exists():
            return candidato
    raise RuntimeError("No está Chrome ni Edge. Hace falta uno de los dos para armar el PDF.")


def html_a_pdf(html: Path, pdf: Path) -> Path:
    pdf = pdf.resolve()
    html = html.resolve()
    pdf.parent.mkdir(parents=True, exist_ok=True)
    if pdf.exists():
        pdf.unlink()

    origen = html.as_uri()
    with tempfile.TemporaryDirectory(prefix="chrome-pdf-") as perfil:
        comando = [
            str(_navegador()),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-pdf-header-footer",
            f"--user-data-dir={perfil}",
            f"--print-to-pdf={pdf}",
            origen,
        ]
        proceso = subprocess.run(comando, capture_output=True, text=True, timeout=90)
    if not pdf.exists() or pdf.stat().st_size < 1000 or pdf.read_bytes()[:4] != b"%PDF":
        detalle = (proceso.stderr or proceso.stdout or "").strip()
        raise RuntimeError(f"No se pudo crear el PDF. {detalle}")
    return pdf
