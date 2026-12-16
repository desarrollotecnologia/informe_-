"""Genera los tres PDF de la vitrina y, si corresponde, los envía."""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from app.config import SALIDA, cargar, destinatarios
from app.correo import enviar
from app.hojas import render_compensacion, render_resumen
from app.informe import _suma, fecha_larga, kg, render
from app.pdf import html_a_pdf
from app.vitrina import construir

ZONA = ZoneInfo("America/Bogota")

NOMBRE_GENERAL = "portafolio comercial - vitrina colbeef.pdf"
NOMBRE_RESUMEN = "resumen portafolio comercial - vitrina colbeef.pdf"
NOMBRE_COMPENSACION = "compensacion - vitrina colbeef.pdf"


def _asunto(datos: dict) -> str:
    return f"Portafolio comercial - Vitrina Colbeef · {fecha_larga(datos['hoy'])}"


def _cuerpo_correo(datos: dict) -> str:
    canales = datos["canales"]
    corrales = datos["corrales"]
    if canales["piezas"]:
        texto_canales = f'{canales["piezas"]} medias canales, {kg(canales["kg"])} kg. No entran en el consolidado.'
    else:
        texto_canales = "Sin medias canales en cava. No entran en el consolidado."
    if corrales["animales"]:
        texto_corrales = f'{corrales["animales"]} animales, {kg(corrales["kg"])} kg en pie. No entran en el consolidado.'
    else:
        texto_corrales = "Sin animales en corral."
    return f"""<!DOCTYPE html>
<html lang="es"><body style="font-family:Calibri,Segoe UI,Arial,sans-serif;color:#1c2b24;">
<p>Portafolio comercial del {fecha_larga(datos["hoy"])}.</p>
<p>Inventario consolidado: {kg(datos["kg_total"])} kg.</p>
<p>Rojo, prioridad de retiro: {kg(_suma(datos["vencidos"]))} kg.</p>
<p>Naranja, liquidación inmediata: {kg(_suma(datos["criticos"]))} kg.</p>
<p>Lote especial, campaña de congelados: {kg(_suma(datos["lote"]))} kg.</p>
<p>Medias canales en inventario: {texto_canales}</p>
<p>Animales en corrales: {texto_corrales}</p>
<p>Archivos adjuntos:</p>
<ul>
<li>{NOMBRE_GENERAL}</li>
<li>{NOMBRE_RESUMEN}</li>
<li>{NOMBRE_COMPENSACION}</li>
</ul>
<p>SIRT Colbeef<br>Este mensaje se envía automáticamente.</p>
</body></html>"""


def _texto(datos: dict) -> str:
    canales = datos["canales"]
    corrales = datos["corrales"]
    return "\n".join([
        f"Portafolio comercial - Vitrina Colbeef · {fecha_larga(datos['hoy'])}",
        f"Inventario consolidado: {kg(datos['kg_total'])} kg.",
        f"Rojo, prioridad de retiro: {kg(_suma(datos['vencidos']))} kg.",
        f"Naranja, liquidación inmediata: {kg(_suma(datos['criticos']))} kg.",
        f"Lote especial, campaña de congelados: {kg(_suma(datos['lote']))} kg.",
        f"Medias canales: {canales['piezas']} piezas, {kg(canales['kg'])} kg.",
        f"Corrales: {corrales['animales']} animales, {kg(corrales['kg'])} kg en pie.",
        NOMBRE_GENERAL,
        NOMBRE_RESUMEN,
        NOMBRE_COMPENSACION,
        "SIRT Colbeef. Este mensaje se envía automáticamente.",
    ])


def _guardar(html: str, nombre: str) -> Path:
    SALIDA.mkdir(parents=True, exist_ok=True)
    archivo = SALIDA / f"{Path(nombre).stem}.html"
    archivo.write_text(html, encoding="utf-8")
    return html_a_pdf(archivo, SALIDA / nombre)


def generar(enviar_correo: bool) -> list[Path]:
    cfg = cargar()
    if not cfg.pg_password:
        raise SystemExit("Falta POSTGRES_PASSWORD en .env")
    print("Leyendo inventario en SIRT...")
    datos = construir(cfg)
    print("Armando los tres PDF...")
    general = _guardar(render(datos), NOMBRE_GENERAL)
    resumen = _guardar(render_resumen(datos), NOMBRE_RESUMEN)
    compensacion = _guardar(render_compensacion(datos), NOMBRE_COMPENSACION)
    pdfs = [general, resumen, compensacion]
    (SALIDA / "informe-ultimo.pdf").write_bytes(general.read_bytes())
    for pdf in pdfs:
        print(f"Listo: {pdf}")
    print(
        f"Total {kg(datos['kg_total'])} kg · cortes {kg(datos['kg_cortes'])} · "
        f"subproductos {kg(datos['kg_aprovechamientos'])} · coproductos {kg(datos['kg_coproductos'])}"
    )
    if datos["aviso_coproductos"]:
        print(datos["aviso_coproductos"])
    if not enviar_correo:
        return pdfs

    correos = destinatarios()
    print(f"Enviando a {len(correos)} destinatario(s) desde {cfg.smtp_from}")
    enviar(cfg, correos, _asunto(datos), _cuerpo_correo(datos), _texto(datos), pdfs)
    marca = SALIDA / f"envio-{datos['hoy'].isoformat()}.txt"
    marca.write_text(datetime.now(ZONA).isoformat(), encoding="utf-8")
    print("Correo enviado con los tres PDF.")
    return pdfs


def _marca(hoy) -> Path:
    return SALIDA / f"envio-{hoy.isoformat()}.txt"


def _lock(hoy) -> Path:
    return SALIDA / f"envio-{hoy.isoformat()}.lock"


def _toca(cfg, ahora: datetime) -> bool:
    if ahora.weekday() + 1 not in cfg.dias_envio:
        return False
    if _marca(ahora.date()).exists():
        return False
    hora, minuto = (int(parte) for parte in cfg.hora_envio.split(":", 1))
    limite = ahora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
    return ahora + timedelta(minutes=2) >= limite


def _tomar(hoy) -> bool:
    SALIDA.mkdir(parents=True, exist_ok=True)
    lock = _lock(hoy)
    if lock.exists() and time.time() - lock.stat().st_mtime < 20 * 60:
        print("Ya hay un envío en curso.")
        return False
    if lock.exists():
        lock.unlink()
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        print("Ya hay un envío en curso.")
        return False
    os.close(fd)
    return True


def _soltar(hoy) -> None:
    lock = _lock(hoy)
    if lock.exists():
        lock.unlink()


def recuperar() -> bool:
    cfg = cargar()
    ahora = datetime.now(ZONA)
    if _marca(ahora.date()).exists():
        print("El correo de hoy ya se envió.")
        return False
    if not _toca(cfg, ahora):
        print(f"Todavía no corresponde el envío de las {cfg.hora_envio}.")
        return False
    if not _tomar(ahora.date()):
        return False
    try:
        generar(True)
    finally:
        _soltar(ahora.date())
    return True


def programar() -> None:
    cfg = cargar()
    print(f"Programado a las {cfg.hora_envio} (America/Bogota), días {list(cfg.dias_envio)}.")
    print("Si el servidor se reinicia, al-iniciar.bat envía el pendiente. instalar-tareas.bat deja las dos tareas.")
    while True:
        try:
            cfg = cargar()
            ahora = datetime.now(ZONA)
            if _toca(cfg, ahora):
                recuperar()
                time.sleep(90)
                continue
        except Exception as exc:
            print("No se pudo enviar:", exc)
            time.sleep(300)
            continue
        time.sleep(30)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Portafolio comercial de la vitrina Colbeef.")
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--enviar", action="store_true", help="Genera los tres PDF y los envía ahora.")
    grupo.add_argument("--recuperar", action="store_true", help="Envía hoy solo si ya pasó la hora y todavía no salió.")
    grupo.add_argument("--programar", action="store_true", help="Espera la hora y envía cada día configurado.")
    args = parser.parse_args(argv)
    if args.programar:
        programar()
        return
    if args.recuperar:
        recuperar()
        return
    if args.enviar:
        hoy = datetime.now(ZONA).date()
        if not _tomar(hoy):
            raise SystemExit(1)
        try:
            generar(True)
        finally:
            _soltar(hoy)
        return
    generar(False)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
