"""Inventario del portafolio leído de la vista de SIRT, más medias canales y corrales.

Los cortes salen de trazabilidad_proceso.vw_pbi05, cliente COLBEEF S.A.S,
sin la ubicación Alistamiento. El peso es la suma de kilos_producto.
Los coproductos salen del stock real de MySQL y no tienen estado térmico.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.config import ROOT, Config
from app.inventario import _conectar, _leer_coproductos, _sumar

ZONA = ZoneInfo("America/Bogota")
_ESPACIOS = re.compile(r"\s+")


def clave_nombre(nombre: str) -> str:
    texto = unicodedata.normalize("NFD", (nombre or "").strip().upper())
    texto = "".join(ch for ch in texto if unicodedata.category(ch) != "Mn")
    return _ESPACIOS.sub(" ", texto)


def ficha_tecnica() -> list[tuple[str, float]]:
    path = ROOT / "ficha_tecnica_colbeef.txt"
    if not path.exists():
        raise FileNotFoundError("Falta ficha_tecnica_colbeef.txt junto al proyecto.")
    lineas: list[tuple[str, float]] = []
    for linea in path.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        nombre, peso = linea.split("\t", 1)
        lineas.append((nombre.strip(), float(peso.replace(",", "."))))
    if not lineas:
        raise RuntimeError("ficha_tecnica_colbeef.txt no tiene cortes.")
    return lineas


def _termico_nombre(valor: str | None) -> str:
    texto = (valor or "").strip()
    baja = texto.lower()
    if "cong" in baja:
        return "Congelado"
    if "refr" in baja:
        return "Refrigerado"
    return texto or "Por identificar"


def _franja(fila: dict) -> str:
    dias = fila["dias"]
    if dias is not None and dias <= 0:
        return "vencido"
    if fila["campana"]:
        return "lote"
    if fila.get("yv"):
        return "yv"
    if dias is None:
        return "sano"
    if dias < 8:
        return "critico"
    if dias < 15:
        return "preventivo"
    return "sano"


def _leer_vista(cfg: Config, cur, hoy: date) -> list[dict]:
    cur.execute("SET statement_timeout = '120s'")
    cur.execute(
        """
        SELECT btrim(descripcion_productos) AS corte,
               categoria,
               tipo_conservacion,
               btrim(lote_interno) AS lote,
               fecha_vencimiento::date,
               fecha_produccion::date,
               round(sum(kilos_producto)::numeric, 3) AS kg
        FROM trazabilidad_proceso.vw_pbi05
        WHERE cliente = 'COLBEEF S.A.S'
          AND (ubicacion IS NULL OR ubicacion <> 'Alistamiento')
          AND COALESCE(kilos_producto, 0) > 0
        GROUP BY 1, 2, 3, 4, 5, 6
        """
    )
    marcados = set(cfg.lotes)
    marcados_yv = set(cfg.lotes_yv)
    filas = []
    for corte, categoria, termico, lote, vence, produccion, kg in cur.fetchall():
        termico = _termico_nombre(termico)
        nombre = _ESPACIOS.sub(" ", (corte or "").strip()) or "Corte por identificar"
        es_corte = (categoria or "").startswith("Productos")
        dias = (vence - hoy).days if vence is not None else None
        filas.append(
            {
                "corte": nombre,
                "categoria": "cortes" if es_corte else "aprovechamiento",
                "termico": termico,
                "codigo": lote or "",
                "vence": vence,
                "produccion": produccion,
                "kg": float(kg or 0),
                "dias": dias,
                "campana": bool(lote) and lote in marcados and es_corte,
                "yv": bool(lote) and lote in marcados_yv and es_corte and lote not in marcados,
            }
        )
    return filas


def _leer_canales(cfg: Config, cur) -> dict:
    cur.execute("SET statement_timeout = '60s'")
    cur.execute(
        """
        SELECT count(*) AS piezas,
               coalesce(sum(
                 CASE pp.id_tipo_parte_producto
                   WHEN 4 THEN coalesce(p.peso_media_canal_1, 0)
                   WHEN 5 THEN coalesce(p.peso_media_canal_2, 0)
                   ELSE coalesce(p.peso_media_canal_1, 0) + coalesce(p.peso_media_canal_2, 0)
                 END
               ), 0) AS kg
        FROM trazabilidad_proceso.parte_producto_cava_riel r
        JOIN trazabilidad_proceso.parte_producto pp
          ON pp.id = r.id_parte_producto
         AND pp.id_producto = r.id_producto
        JOIN trazabilidad_proceso.producto p ON p.id = r.id_producto
        JOIN trazabilidad_proceso.producto_empresa pe
          ON pe.id_producto = p.id
         AND pe.activo IS TRUE
         AND pe.id_empresa = %s
        WHERE r.fecha_salida IS NULL
          AND pp.id_tipo_parte_producto IN (3, 4, 5)
          AND NOT EXISTS (
                SELECT 1
                FROM trazabilidad_proceso.parte_producto_cava_riel r2
                WHERE r2.id_producto = r.id_producto
                  AND r2.id_parte_producto = r.id_parte_producto
                  AND r2.id > r.id
          )
        """,
        (cfg.empresa_id,),
    )
    piezas, peso = cur.fetchone()
    return {"piezas": int(piezas or 0), "kg": round(float(peso or 0), 3), "aviso": None}


def _leer_corrales(cfg: Config, cur) -> dict:
    cur.execute("SET statement_timeout = '40s'")
    cur.execute(
        """
        SELECT c.identificacion,
               count(*) AS animales,
               coalesce(sum(p.peso_animal_pie), 0) AS kg
        FROM trazabilidad_proceso.corral_producto cp
        JOIN trazabilidad_proceso.producto p ON p.id = cp.id_producto
        JOIN trazabilidad_proceso.corral c ON c.id = cp.id_corral
        WHERE cp.estado IS TRUE
          AND p.fecha_insensibilizacion IS NULL
          AND EXISTS (
                SELECT 1
                FROM trazabilidad_proceso.producto_empresa pe
                WHERE pe.id_producto = cp.id_producto
                  AND pe.activo IS TRUE
                  AND pe.id_empresa = %s
          )
        GROUP BY c.identificacion
        ORDER BY c.identificacion
        """,
        (cfg.empresa_id,),
    )
    corrales = [(nombre or "sin corral", int(cuenta), float(peso or 0)) for nombre, cuenta, peso in cur.fetchall()]
    return {
        "animales": sum(item[1] for item in corrales),
        "kg": round(sum(item[2] for item in corrales), 3),
        "corrales": corrales,
        "aviso": None,
    }


def _agrupar(filas: list[dict]) -> list[dict]:
    grupos: dict[tuple, dict] = {}
    for fila in filas:
        clave = (fila["corte"], fila["termico"], fila["categoria"])
        grupo = grupos.get(clave)
        if grupo is None:
            grupo = {
                "corte": fila["corte"],
                "termico": fila["termico"],
                "categoria": fila["categoria"],
                "kg": 0.0,
                "dias": [],
            }
            grupos[clave] = grupo
        grupo["kg"] += fila["kg"]
        if fila["dias"] is not None:
            grupo["dias"].append(fila["dias"])
    salida = []
    for grupo in grupos.values():
        dias = grupo.pop("dias")
        grupo["kg"] = round(grupo["kg"], 3)
        grupo["dias_min"] = min(dias) if dias else None
        grupo["dias_max"] = max(dias) if dias else None
        salida.append(grupo)
    salida.sort(key=lambda item: (-item["kg"], item["corte"]))
    return salida


def _por_nombre(filas: list[dict]) -> list[dict]:
    totales: dict[str, float] = defaultdict(float)
    for fila in filas:
        totales[fila["corte"]] += fila["kg"]
    lineas = [{"corte": nombre, "kg": round(kg, 3)} for nombre, kg in totales.items() if kg > 0]
    lineas.sort(key=lambda item: (-item["kg"], item["corte"]))
    return lineas


def _termico(filas: list[dict]) -> list[dict]:
    totales: dict[str, float] = defaultdict(float)
    for fila in filas:
        totales[fila["termico"]] += fila["kg"]
    orden = {"Congelado": 0, "Refrigerado": 1}
    lineas = [{"estado": nombre, "kg": round(kg, 3)} for nombre, kg in totales.items()]
    lineas.sort(key=lambda item: (orden.get(item["estado"], 9), -item["kg"]))
    return lineas


def construir(cfg: Config, hoy: date | None = None) -> dict:
    hoy = hoy or datetime.now(ZONA).date()
    conn = _conectar(cfg)
    aviso_canales = None
    aviso_corrales = None
    try:
        cur = conn.cursor()
        lineas = _leer_vista(cfg, cur, hoy)
        try:
            canales = _leer_canales(cfg, cur)
        except Exception as exc:
            conn.rollback()
            canales = {"piezas": 0, "kg": 0.0, "aviso": "No se pudieron leer las medias canales."}
            aviso_canales = str(exc)
            cur = conn.cursor()
        try:
            corrales = _leer_corrales(cfg, cur)
        except Exception as exc:
            conn.rollback()
            corrales = {"animales": 0, "kg": 0.0, "corrales": [], "aviso": "No se pudieron leer los corrales."}
            aviso_corrales = str(exc)
        coproductos, aviso = _leer_coproductos(cfg)
    finally:
        conn.close()
    if aviso_canales:
        print("Medias canales:", aviso_canales)
    if aviso_corrales:
        print("Corrales:", aviso_corrales)

    for fila in lineas:
        fila["franja"] = _franja(fila)

    cortes = [fila for fila in lineas if fila["categoria"] == "cortes"]
    subproductos = [fila for fila in lineas if fila["categoria"] == "aprovechamiento"]

    def de(franja: str, origen: list[dict]) -> list[dict]:
        return _agrupar([fila for fila in origen if fila["franja"] == franja])

    vencidos = de("vencido", cortes) + de("vencido", subproductos)
    criticos = de("critico", cortes) + de("critico", subproductos)
    preventivos = de("preventivo", cortes) + de("preventivo", subproductos)
    lote = de("lote", cortes)
    yv = de("yv", cortes)
    for grupo in (vencidos, criticos, preventivos, lote, yv):
        grupo.sort(key=lambda item: (-item["kg"], item["corte"]))

    sano_cortes = [fila for fila in cortes if fila["franja"] == "sano"]
    orden_lotes = {codigo: i for i, codigo in enumerate(cfg.lotes)}
    lotes = sorted(
        {fila["codigo"] for fila in cortes if fila["campana"] and fila["franja"] == "lote" and fila["kg"] > 0},
        key=lambda codigo: (orden_lotes.get(codigo, 999), codigo),
    )
    orden_yv = {codigo: i for i, codigo in enumerate(cfg.lotes_yv)}
    kg_yv: dict[str, float] = defaultdict(float)
    for fila in cortes:
        if fila.get("yv") and fila["franja"] == "yv" and fila["kg"] > 0:
            kg_yv[fila["codigo"]] += fila["kg"]
    yv_lotes = [
        {"codigo": codigo, "kg": round(peso, 3)}
        for codigo, peso in sorted(kg_yv.items(), key=lambda item: (orden_yv.get(item[0], 999), item[0]))
    ]
    maduros = [
        fila for fila in lineas
        if fila["termico"] == "Congelado"
        and fila["produccion"] is not None
        and fila["produccion"] < hoy - timedelta(days=cfg.dias_refrigerado)
        and not fila["campana"]
        and not fila.get("yv")
    ]

    kg_cortes = _sumar(cortes)
    kg_sub = _sumar(subproductos)
    kg_copro = _sumar([{"kg": item["kg"]} for item in coproductos]) if not aviso else 0.0

    return {
        "generado": datetime.now(ZONA),
        "hoy": hoy,
        "aviso_coproductos": aviso,
        "kg_cortes": kg_cortes,
        "kg_aprovechamientos": kg_sub,
        "kg_coproductos": kg_copro,
        "kg_total": round(kg_cortes + kg_sub + kg_copro, 3),
        "termico": _termico(lineas),
        "vencidos": vencidos,
        "criticos": criticos,
        "preventivos": preventivos,
        "lote": lote,
        "lote_fecha": cfg.lote_especial,
        "lotes": lotes,
        "yv": yv,
        "lotes_yv": yv_lotes,
        "lotes_yv_pedidos": list(cfg.lotes_yv),
        "sano_cortes_kg": _sumar(sano_cortes),
        "sano_cortes_sin_fecha": _sumar([fila for fila in sano_cortes if fila["vence"] is None]),
        "aprovechamientos": _agrupar(subproductos),
        "coproductos": coproductos,
        "cortes_nombre": _por_nombre(cortes),
        "canales": canales,
        "corrales": corrales,
        "critico_hasta": cfg.critico_hasta,
        "preventivo_hasta": cfg.preventivo_hasta,
        "dias_inventario": cfg.dias_inventario,
        "dias_refrigerado": cfg.dias_refrigerado,
        "dias_coproductos": cfg.dias_coproductos,
        "congelado_maduro_kg": _sumar(maduros),
        "congelado_maduro_desde": min((fila["produccion"] for fila in maduros), default=None),
        "congelado_maduro_hasta": max((fila["produccion"] for fila in maduros), default=None),
    }
