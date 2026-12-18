"""Lectura de .env y de la lista de destinatarios."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SALIDA = ROOT / "salida"


def _cargar_env() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        path = ROOT / ".env"
        if not path.exists():
            return
        for linea in path.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            clave, valor = linea.split("=", 1)
            os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))
        return
    load_dotenv(ROOT / ".env")


def _entero(clave: str, defecto: int) -> int:
    try:
        return int(os.environ.get(clave, "").strip() or defecto)
    except ValueError:
        return defecto


def _fecha(clave: str) -> date | None:
    texto = (os.environ.get(clave) or "").strip()
    if not texto:
        return None
    anio, mes, dia = texto.split("-")
    return date(int(anio), int(mes), int(dia))


def _codigos(nombre: str) -> list[str]:
    path = ROOT / nombre
    if not path.exists():
        return []
    codigos: list[str] = []
    for linea in path.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        codigos.append(linea)
    return codigos


def lotes() -> list[str]:
    return _codigos("lotes.txt")


def lotes_yv() -> list[str]:
    return _codigos("lotes_yv.txt")


def destinatarios() -> list[str]:
    path = ROOT / "destinatarios.txt"
    if not path.exists():
        return []
    correos: list[str] = []
    for linea in path.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        correos.append(linea)
    return correos


@dataclass(frozen=True)
class Config:
    pg_host: str
    pg_port: int
    pg_db: str
    pg_user: str
    pg_password: str
    mysql_host: str
    mysql_port: int
    mysql_db: str
    mysql_user: str
    mysql_password: str
    dias_inventario: int
    dias_refrigerado: int
    dias_coproductos: int
    empresa_id: int
    lotes: tuple[str, ...]
    lotes_yv: tuple[str, ...]
    lote_especial: date | None
    critico_hasta: int
    preventivo_hasta: int
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    smtp_from: str
    smtp_from_name: str
    smtp_use_tls: bool
    hora_envio: str
    dias_envio: tuple[int, ...]
    tolerancia_minutos: int

    @property
    def smtp_listo(self) -> bool:
        return bool(self.smtp_host and self.smtp_user and self.smtp_password and self.smtp_from)


def cargar() -> Config:
    _cargar_env()
    dias = []
    for parte in (os.environ.get("DIAS_ENVIO") or "1,2,3,4,5,6,7").split(","):
        parte = parte.strip()
        if parte.isdigit():
            dias.append(int(parte))
    def _si(clave: str) -> bool:
        return (os.environ.get(clave) or "").strip().lower() in {"1", "true", "si", "sí", "yes"}

    use_tls = _si("SMTP_USE_TLS")
    if _si("SMTP_USE_SSL"):
        use_tls = False
    return Config(
        pg_host=os.environ.get("POSTGRES_HOST", "10.64.1.47"),
        pg_port=_entero("POSTGRES_PORT", 5432),
        pg_db=os.environ.get("POSTGRES_DB", "sirt"),
        pg_user=os.environ.get("POSTGRES_USER", "acceso"),
        pg_password=os.environ.get("POSTGRES_PASSWORD", ""),
        mysql_host=os.environ.get("MYSQL_HOST", "192.168.20.205"),
        mysql_port=_entero("MYSQL_PORT", 3306),
        mysql_db=os.environ.get("MYSQL_DB", "inventario_subproductos"),
        mysql_user=os.environ.get("MYSQL_USER", "dev_colbeef"),
        mysql_password=os.environ.get("MYSQL_PASSWORD", ""),
        dias_inventario=_entero("DIAS_INVENTARIO", 450),
        dias_refrigerado=_entero("DIAS_REFRIGERADO", 45),
        dias_coproductos=_entero("DIAS_COPRODUCTOS", 21),
        empresa_id=_entero("EMPRESA_ID", 9999),
        lotes=tuple(lotes()),
        lotes_yv=tuple(lotes_yv()),
        lote_especial=_fecha("LOTE_ESPECIAL_FECHA"),
        critico_hasta=_entero("CRITICO_HASTA", 6),
        preventivo_hasta=_entero("PREVENTIVO_HASTA", 13),
        smtp_host=(os.environ.get("SMTP_HOST") or "").strip(),
        smtp_port=_entero("SMTP_PORT", 465),
        smtp_user=(os.environ.get("SMTP_USER") or os.environ.get("SMTP_USERNAME") or "").strip(),
        smtp_password=(os.environ.get("SMTP_PASSWORD") or "").strip().strip('"').strip("'"),
        smtp_from=(os.environ.get("SMTP_FROM") or os.environ.get("SMTP_FROM_EMAIL") or "").strip(),
        smtp_from_name=(os.environ.get("SMTP_FROM_NAME") or "SIRT Colbeef").strip(),
        smtp_use_tls=use_tls,
        hora_envio=(os.environ.get("HORA_ENVIO") or "06:00").strip(),
        dias_envio=tuple(dias or [1, 2, 3, 4, 5, 6, 7]),
        tolerancia_minutos=_entero("TOLERANCIA_MINUTOS", 20),
    )
