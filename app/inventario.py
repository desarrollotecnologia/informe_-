"""Inventario en cava leído de SIRT y clasificado para el comité.

Regla de stock de desposte (cortes y aprovechamientos):
solo el propietario Colbeef S.A.S. La última caja vigente del producto no
tiene fecha de despacho, el producto sigue vigente y fue elaborado dentro
de la ventana configurada.

Regla de coproductos:
el stock real del Inventario de Subproductos. Ingreso de producción y entrada
por ajuste suman; salida, merma y devolución restan.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

import mysql.connector
import psycopg2

from app.config import Config

_NOMBRES_COPRODUCTO = {
    "VIRILES": "Viriles",
    "OREJAS": "Orejas",
    "BILIS": "Bilis",
    "CARNE INDUSTRIAL": "Carne industrial",
    "ESOFAGOS": "Esófagos",
    "TRAQUEAS": "Tráqueas",
    "BORLAS": "Borlas",
    "VEJIGAS": "Vejigas",
}

_PARTICULAS = {"de", "del", "la", "el", "y", "en", "con", "para", "o", "a"}
_PREFIJO = re.compile(r"^(?:d|e|r|p|t)-", re.IGNORECASE)


def nombre_comercial(nombre: str | None) -> str:
    texto = re.sub(r"\s+", " ", (nombre or "").strip())
    texto = re.sub(r"^\(\d+\)\s*", "", texto)
    texto = re.sub(r"^\d+\s+", "", texto)
    texto = _PREFIJO.sub("", texto).strip(" -")
    if not texto:
        return "Corte por identificar"
    if texto != texto.upper():
        return texto
    palabras = []
    for i, palabra in enumerate(texto.split(" ")):
        baja = palabra.lower()
        if i and baja in _PARTICULAS:
            palabras.append(baja)
        else:
            palabras.append(baja.capitalize())
    return " ".join(palabras)


def _kg(valor) -> float:
    if valor is None:
        return 0.0
    return float(valor)


def _conectar(cfg: Config):
    conn = psycopg2.connect(
        host=cfg.pg_host,
        port=cfg.pg_port,
        dbname=cfg.pg_db,
        user=cfg.pg_user,
        password=cfg.pg_password,
        connect_timeout=8,
    )
    conn.set_session(readonly=True, autocommit=True)
    return conn


def _leer_desposte(cfg: Config, cur) -> list[dict]:
    cur.execute("SET statement_timeout = '120s'")
    cur.execute(
        """
        WITH ultimo AS (
            SELECT DISTINCT ON (pd.id)
                   pd.id,
                   pd.peso,
                   pd.fecha_vencimiento::date AS fecha_vencimiento,
                   pd.fecha_creacion::date AS fecha_produccion,
                   c.nombre AS corte,
                   cc.id AS id_categoria,
                   cj.fecha_despacho,
                   l.codigo AS codigo,
                   l.fecha_creacion::date AS fecha_lote,
                   tc.nombre AS termico
            FROM desposte.producto_desposte pd
            JOIN desposte.caja_producto_desposte cpd
              ON cpd.id_producto_desposte = pd.id
             AND cpd.fecha_fin_vigencia IS NULL
            JOIN desposte.caja cj
              ON cj.id = cpd.id_caja
             AND cj.fecha_fin_vigencia IS NULL
            JOIN desposte.nombre_corte nc ON nc.id = pd.id_nombre_corte
            JOIN desposte.corte c ON c.id = nc.id_corte
            JOIN desposte.categoria_corte cc ON cc.id = c.id_categoria_corte
            JOIN desposte.lote l ON l.id = pd.id_lote
            JOIN desposte.plan_desposte pl ON pl.id = l.id_plan_desposte
            JOIN desposte.pedido pe ON pe.id = pl.id_pedido
            JOIN desposte.ficha_empresa fe ON fe.id = pe.id_ficha_empresa
            JOIN organizaciones.empresa e ON e.id = fe.id_empresa
            LEFT JOIN desposte.tipo_conservacion tc ON tc.id = pd.id_tipo_conservacion
            WHERE pd.fecha_fin_vigencia IS NULL
              AND pd.fecha_creacion >= CURRENT_DATE - make_interval(days => %s)
              AND cc.id IN (1, 2)
              AND e.id = %s
            ORDER BY pd.id, cpd.fecha_creacion DESC NULLS LAST, cpd.id DESC
        )
        SELECT id_categoria,
               corte,
               termico,
               codigo,
               fecha_vencimiento,
               fecha_produccion,
               fecha_lote,
               round(sum(peso)::numeric, 3) AS kg
        FROM ultimo
        WHERE fecha_despacho IS NULL
          AND COALESCE(peso, 0) > 0
        GROUP BY 1, 2, 3, 4, 5, 6, 7
        """,
        (cfg.dias_inventario, cfg.empresa_id),
    )
    marcados = set(cfg.lotes)
    filas = []
    for cat, corte, termico, codigo, vence, produccion, lote, kg in cur.fetchall():
        filas.append(
            {
                "categoria": "cortes" if cat == 1 else "aprovechamiento",
                "corte": nombre_comercial(corte),
                "termico": (termico or "").strip() or "Por identificar",
                "codigo": codigo,
                "vence": vence,
                "produccion": produccion,
                "lote": lote,
                "kg": _kg(kg),
                "campana": codigo in marcados,
            }
        )
    return filas


def detalle(cfg: Config, hoy: date | None = None) -> list[dict]:
    """Líneas de desposte con lote, unidades y días, bajo la misma regla del informe."""
    hoy = hoy or date.today()
    conn = _conectar(cfg)
    try:
        cur = conn.cursor()
        cur.execute("SET statement_timeout = '120s'")
        cur.execute(
            """
            WITH ultimo AS (
                SELECT DISTINCT ON (pd.id)
                       pd.id,
                       pd.peso,
                       pd.fecha_vencimiento::date AS fecha_vencimiento,
                       pd.fecha_creacion::date AS fecha_produccion,
                       c.nombre AS corte,
                       cc.id AS id_categoria,
                       cj.fecha_despacho,
                       l.codigo AS lote,
                       tc.nombre AS termico
                FROM desposte.producto_desposte pd
                JOIN desposte.caja_producto_desposte cpd
                  ON cpd.id_producto_desposte = pd.id
                 AND cpd.fecha_fin_vigencia IS NULL
                JOIN desposte.caja cj
                  ON cj.id = cpd.id_caja
                 AND cj.fecha_fin_vigencia IS NULL
                JOIN desposte.nombre_corte nc ON nc.id = pd.id_nombre_corte
                JOIN desposte.corte c ON c.id = nc.id_corte
                JOIN desposte.categoria_corte cc ON cc.id = c.id_categoria_corte
                JOIN desposte.lote l ON l.id = pd.id_lote
                JOIN desposte.plan_desposte pl ON pl.id = l.id_plan_desposte
                JOIN desposte.pedido pe ON pe.id = pl.id_pedido
                JOIN desposte.ficha_empresa fe ON fe.id = pe.id_ficha_empresa
                JOIN organizaciones.empresa e ON e.id = fe.id_empresa
                LEFT JOIN desposte.tipo_conservacion tc ON tc.id = pd.id_tipo_conservacion
                WHERE pd.fecha_fin_vigencia IS NULL
                  AND pd.fecha_creacion >= CURRENT_DATE - make_interval(days => %s)
                  AND cc.id IN (1, 2)
                  AND e.id = %s
                ORDER BY pd.id, cpd.fecha_creacion DESC NULLS LAST, cpd.id DESC
            )
            SELECT id_categoria,
                   corte,
                   termico,
                   lote,
                   fecha_vencimiento,
                   fecha_produccion,
                   count(*) AS und,
                   round(sum(peso)::numeric, 3) AS kg
            FROM ultimo
            WHERE fecha_despacho IS NULL
              AND COALESCE(peso, 0) > 0
            GROUP BY 1, 2, 3, 4, 5, 6
            """,
            (cfg.dias_inventario, cfg.empresa_id),
        )
        rows = cur.fetchall()
    finally:
        conn.close()

    limite = hoy - timedelta(days=cfg.dias_refrigerado)
    marcados = set(cfg.lotes)
    salida = []
    for cat, corte, termico, lote, vence, produccion, und, kg in rows:
        termico = (termico or "").strip() or "Por identificar"
        if termico == "Refrigerado" and (produccion is None or produccion < limite):
            continue
        categoria = "cortes" if cat == 1 else "aprovechamiento"
        dias = (vence - hoy).days if vence is not None else None
        if dias is None:
            estado = "sin fecha"
        elif dias < 0:
            estado = "vencido"
        elif dias <= 15:
            estado = "top15"
        else:
            estado = "buena"
        campana = lote in marcados and categoria == "cortes"
        franja = _franja(
            {
                "categoria": categoria,
                "termico": termico,
                "vence": vence,
                "produccion": produccion,
                "lote": produccion,
                "campana": campana,
            },
            hoy,
            cfg,
        )
        salida.append(
            {
                "producto": nombre_comercial(corte),
                "lote": lote,
                "conservacion": termico,
                "categoria": "Cortes" if cat == 1 else "Aprovechamientos",
                "und": int(und),
                "dias": dias,
                "kg": round(_kg(kg), 3),
                "estado": estado,
                "franja": franja,
                "indicador": campana,
            }
        )
    salida.sort(key=lambda item: (-item["kg"], item["producto"], item["lote"]))
    return salida


def _nombre_coproducto(producto: str) -> str:
    clave = (producto or "").strip().upper()
    if clave in _NOMBRES_COPRODUCTO:
        return _NOMBRES_COPRODUCTO[clave]
    return nombre_comercial(producto)


def _leer_coproductos(cfg: Config) -> tuple[list[dict], str | None]:
    if not cfg.mysql_password:
        return [], "Falta MYSQL_PASSWORD en .env. Los coproductos salen del Inventario de Subproductos."
    try:
        conn = mysql.connector.connect(
            host=cfg.mysql_host,
            port=cfg.mysql_port,
            user=cfg.mysql_user,
            password=cfg.mysql_password,
            database=cfg.mysql_db,
            connection_timeout=8,
        )
    except mysql.connector.Error as exc:
        return [], (
            "No se pudo leer el Inventario de Subproductos "
            f"({exc}). Cortes y aprovechamientos sí quedaron actualizados."
        )
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT PRODUCTO,
                   SUM(CASE
                         WHEN TIPO_DE_MOVIMIENTO IN ('INGRESO DE PRODUCCION', 'ENTRADA POR AJUSTE')
                         THEN PESO
                         ELSE -PESO
                       END) AS STOCK_KG
            FROM movimientos
            GROUP BY PRODUCTO
            """
        )
        lineas = [
            {
                "producto": _nombre_coproducto(producto),
                "kg": round(_kg(stock), 3),
                "termico": "Congelado",
            }
            for producto, stock in cur.fetchall()
        ]
    finally:
        conn.close()
    lineas.sort(key=lambda item: (-item["kg"], item["producto"]))
    return lineas, None


def _es_lote(fila: dict, lote_fecha: date | None) -> bool:
    return bool(fila.get("campana"))


def _franja(fila: dict, hoy: date, cfg: Config) -> str:
    if fila.get("campana") and fila["categoria"] == "cortes":
        return "lote"
    vence = fila["vence"]
    if vence is None:
        return "sano"
    dias = (vence - hoy).days
    if dias < 0:
        return "vencido"
    if dias < 8:
        return "critico"
    if dias < 15:
        return "preventivo"
    return "sano"


def _agrupar(filas: list[dict], extra: tuple[str, ...] = ()) -> list[dict]:
    grupos: dict[tuple, dict] = {}
    for fila in filas:
        clave = (fila["corte"], fila["termico"], *tuple(fila.get(campo) for campo in extra))
        grupo = grupos.get(clave)
        if grupo is None:
            grupo = {
                "corte": fila["corte"],
                "termico": fila["termico"],
                "kg": 0.0,
                "dias": [],
            }
            for campo in extra:
                grupo[campo] = fila.get(campo)
            grupos[clave] = grupo
        grupo["kg"] += fila["kg"]
        if fila["vence"] is not None:
            grupo["dias"].append((fila["vence"] - fila["_hoy"]).days)
    salida = []
    for grupo in grupos.values():
        dias = grupo.pop("dias")
        grupo["kg"] = round(grupo["kg"], 3)
        grupo["dias_min"] = min(dias) if dias else None
        grupo["dias_max"] = max(dias) if dias else None
        salida.append(grupo)
    salida.sort(key=lambda item: (-item["kg"], item["corte"]))
    return salida


def _sumar(filas: list[dict]) -> float:
    return round(sum(fila["kg"] for fila in filas), 3)


def _termico(filas: list[dict]) -> list[dict]:
    totales: dict[str, float] = defaultdict(float)
    for fila in filas:
        totales[fila["termico"]] += fila["kg"]
    orden = {"Congelado": 0, "Refrigerado": 1, "Por identificar": 2}
    lineas = [{"estado": nombre, "kg": round(kg, 3)} for nombre, kg in totales.items()]
    lineas.sort(key=lambda item: (-item["kg"], orden.get(item["estado"], 9)))
    return lineas


def _lotes_con_saldo(cortes: list[dict], cfg: Config) -> list[str]:
    """Códigos marcados que todavía tienen cortes en cava. Si no queda saldo, la lista sale vacía."""
    orden = {codigo: i for i, codigo in enumerate(cfg.lotes)}
    vigentes = {
        fila["codigo"]
        for fila in cortes
        if fila.get("campana") and fila.get("codigo") and fila["kg"] > 0
    }
    return sorted(vigentes, key=lambda codigo: (orden.get(codigo, 999), codigo))


def construir(cfg: Config, hoy: date | None = None) -> dict:
    hoy = hoy or date.today()
    conn = _conectar(cfg)
    try:
        cur = conn.cursor()
        desposte = _leer_desposte(cfg, cur)
        coproductos, aviso = _leer_coproductos(cfg)
    finally:
        conn.close()

    limite_ref = hoy - timedelta(days=cfg.dias_refrigerado)
    desposte = [
        fila for fila in desposte
        if fila["termico"] != "Refrigerado"
        or (fila["produccion"] is not None and fila["produccion"] >= limite_ref)
    ]
    maduros = [
        fila for fila in desposte
        if fila["termico"] == "Congelado"
        and fila["produccion"] is not None
        and fila["produccion"] < limite_ref
        and not _es_lote(fila, cfg.lote_especial)
    ]

    for fila in desposte:
        fila["_hoy"] = hoy
        fila["franja"] = _franja(fila, hoy, cfg)

    cortes = [fila for fila in desposte if fila["categoria"] == "cortes"]
    aprovechamientos = [fila for fila in desposte if fila["categoria"] == "aprovechamiento"]

    def de(franja: str, origen: list[dict]) -> list[dict]:
        return _agrupar([fila for fila in origen if fila["franja"] == franja])

    vencidos = _marcar(de("vencido", cortes), "cortes") + _marcar(de("vencido", aprovechamientos), "aprovechamiento")
    criticos = _marcar(de("critico", cortes), "cortes") + _marcar(de("critico", aprovechamientos), "aprovechamiento")
    preventivos = _marcar(de("preventivo", cortes), "cortes") + _marcar(de("preventivo", aprovechamientos), "aprovechamiento")
    lote = _marcar(de("lote", cortes), "cortes")
    for grupo in (vencidos, criticos, preventivos, lote):
        grupo.sort(key=lambda item: (-item["kg"], item["corte"]))

    sano_cortes = [fila for fila in cortes if fila["franja"] == "sano"]
    sano_aprov = [fila for fila in aprovechamientos if fila["franja"] == "sano"]

    kg_cortes = _sumar(cortes)
    kg_aprov = _sumar(aprovechamientos)
    kg_copro = _sumar([{"kg": item["kg"]} for item in coproductos]) if not aviso else 0.0
    kg_total = round(kg_cortes + kg_aprov + kg_copro, 3)

    return {
        "generado": datetime.now().astimezone(),
        "hoy": hoy,
        "aviso_coproductos": aviso,
        "kg_cortes": kg_cortes,
        "kg_aprovechamientos": kg_aprov,
        "kg_coproductos": kg_copro,
        "kg_total": kg_total,
        "termico": _termico(desposte + [{"termico": item["termico"], "kg": item["kg"]} for item in coproductos]),
        "vencidos": vencidos,
        "criticos": criticos,
        "preventivos": preventivos,
        "lote": lote,
        "lote_fecha": cfg.lote_especial,
        "lotes": _lotes_con_saldo(cortes, cfg),
        "sano_cortes_kg": _sumar(sano_cortes),
        "sano_cortes_sin_fecha": _sumar([fila for fila in sano_cortes if fila["vence"] is None]),
        "aprovechamientos": _compactar(_agrupar(aprovechamientos), 24),
        "coproductos": coproductos,
        "critico_hasta": cfg.critico_hasta,
        "preventivo_hasta": cfg.preventivo_hasta,
        "dias_inventario": cfg.dias_inventario,
        "dias_refrigerado": cfg.dias_refrigerado,
        "dias_coproductos": cfg.dias_coproductos,
        "congelado_maduro_kg": _sumar(maduros),
        "congelado_maduro_desde": min((fila["produccion"] for fila in maduros), default=None),
        "congelado_maduro_hasta": max((fila["produccion"] for fila in maduros), default=None),
    }


def _marcar(filas: list[dict], categoria: str) -> list[dict]:
    for fila in filas:
        fila["categoria"] = categoria
    return filas


def _compactar(filas: list[dict], limite: int) -> list[dict]:
    if len(filas) <= limite:
        return filas
    cabeza = filas[: limite - 1]
    resto = filas[limite - 1 :]
    cabeza.append(
        {
            "corte": "Otros aprovechamientos",
            "termico": "Varios",
            "kg": round(sum(item["kg"] for item in resto), 3),
            "dias_min": None,
            "dias_max": None,
        }
    )
    return cabeza
