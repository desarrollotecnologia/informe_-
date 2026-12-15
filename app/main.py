"""Genera el informe de inventario y, si se pide, lo envía o lo deja programado."""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from app.config import SALIDA, cargar, destinatarios
from app.correo import enviar
from app.informe import fecha_larga, kg, render, texto_plano
from app.inventario import construir
from app.pdf import html_a_pdf

ZONA = ZoneInfo("America/Bogota")


def _asunto(datos: dict) -> str:
    return f"Inventario en cava · Comité Gerencial y de Ventas · {fecha_larga(datos['hoy'])}"


def _guardar(html: str, hoy) -> tuple[Path, Path]:
    SALIDA.mkdir(parents=True, exist_ok=True)
    archivo = SALIDA / f"informe-{hoy.isoformat()}.html"
    archivo.write_text(html, encoding="utf-8")
    (SALIDA / "informe-ultimo.html").write_text(html, encoding="utf-8")
    pdf = html_a_pdf(archivo, SALIDA / f"Inventario_en_cava_{hoy.isoformat()}.pdf")
    ultimo_pdf = SALIDA / "informe-ultimo.pdf"
    ultimo_pdf.write_bytes(pdf.read_bytes())
    return archivo, pdf


def _cuerpo_correo(datos: dict) -> str:
    return f"""<!DOCTYPE html>
<html lang="es"><body style="font-family:Calibri,Segoe UI,Arial,sans-serif;color:#1c2b24;">
<p>Adjunto el inventario en cava del {fecha_larga(datos["hoy"])}.</p>
<p>Total {kg(datos["kg_total"])} kg. El detalle, el semáforo y el plan de acción están en el PDF.</p>
<p>Dirección de Control Colbeef.</p>
</body></html>"""


def generar(enviar_correo: bool) -> Path:
    cfg = cargar()
    if not cfg.pg_password:
        raise SystemExit("Falta POSTGRES_PASSWORD en .env")
    print("Leyendo inventario en SIRT...")
    datos = construir(cfg)
    html = render(datos)
    archivo, pdf = _guardar(html, datos["hoy"])
    print(f"Informe listo: {pdf}")
    print(
        f"Total {datos['kg_total']:.1f} kg · cortes {datos['kg_cortes']:.1f} · "
        f"aprovechamientos {datos['kg_aprovechamientos']:.1f} · coproductos {datos['kg_coproductos']:.1f}"
    )
    if datos["aviso_coproductos"]:
        print(datos["aviso_coproductos"])
    if not enviar_correo:
        return pdf

    correos = destinatarios()
    print(f"Enviando a {len(correos)} destinatario(s) desde {cfg.smtp_from}")
    enviar(cfg, correos, _asunto(datos), _cuerpo_correo(datos), texto_plano(datos), pdf)
    marca = SALIDA / f"envio-{datos['hoy'].isoformat()}.txt"
    marca.write_text(datetime.now(ZONA).isoformat(), encoding="utf-8")
    print("Correo enviado con el PDF adjunto. Las respuestas llegan a", cfg.smtp_from)
    return pdf


def _proxima_marca(cfg) -> datetime:
    ahora = datetime.now(ZONA)
    hora, minuto = (int(parte) for parte in cfg.hora_envio.split(":", 1))
    candidato = ahora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
    if ahora - candidato > timedelta(minutes=cfg.tolerancia_minutos) or candidato.weekday() + 1 not in cfg.dias_envio:
        candidato += timedelta(days=1)
        while candidato.weekday() + 1 not in cfg.dias_envio:
            candidato += timedelta(days=1)
    return candidato


def programar() -> None:
    cfg = cargar()
    print(f"Programado a las {cfg.hora_envio} (America/Bogota), días {cfg.dias_envio}.")
    print("Deje esta ventana abierta, o use el Programador de tareas de Windows con enviar.bat.")
    while True:
        ahora = datetime.now(ZONA)
        objetivo = _proxima_marca(cfg)
        espera = (objetivo - ahora).total_seconds()
        if espera > cfg.tolerancia_minutos * 60:
            time.sleep(min(espera - 30, 60))
            continue
        marca = SALIDA / f"envio-{ahora.date().isoformat()}.txt"
        if marca.exists():
            time.sleep(60)
            continue
        try:
            generar(True)
        except Exception as exc:  # el ciclo sigue al día siguiente
            print("No se pudo enviar:", exc)
            time.sleep(300)
        else:
            time.sleep(120)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Informe de inventario en cava para el comité.")
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--enviar", action="store_true", help="Genera el informe y lo envía ahora.")
    grupo.add_argument("--programar", action="store_true", help="Espera la hora configurada y envía cada día hábil.")
    args = parser.parse_args(argv)
    if args.programar:
        programar()
        return
    generar(args.enviar)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
