"""Informe HTML del comité, con la misma estructura del panorama de cava."""

from __future__ import annotations

import base64
import html
import re
from datetime import date, datetime
from pathlib import Path

MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)


def _logo() -> str:
    ruta = Path(__file__).resolve().parent / "assets" / "logo-colbeef.png"
    if not ruta.exists():
        return ""
    datos = base64.b64encode(ruta.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{datos}"


def kg(valor: float) -> str:
    numero = int(round(valor))
    return f"{numero:,}".replace(",", ".")


def pct(parte: float, total: float) -> str:
    if total <= 0:
        return "0,00 %"
    texto = f"{(parte / total) * 100:.2f}".replace(".", ",")
    return f"{texto} %"


def barra(parte: float, total: float, ancho: int = 16) -> str:
    if total <= 0 or parte <= 0:
        return "░" * ancho
    celdas = max(1, min(ancho, round(ancho * parte / total)))
    return "█" * celdas + "░" * (ancho - celdas)


_MESES_CORTOS = ("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")


def fecha_larga(dia: date) -> str:
    return f"{dia.day} de {MESES[dia.month - 1]} de {dia.year}"


def nombre_lote_especial(fecha: date | None) -> str:
    if not fecha:
        return "Lote especial"
    return f"Lote especial ({fecha.day} {_MESES_CORTOS[fecha.month - 1]})"


def nombre_lote_especial_html(fecha: date | None) -> str:
    if not fecha:
        return "Lote especial"
    marca = f"({fecha.day} {_MESES_CORTOS[fecha.month - 1]})"
    return f'Lote especial <span style="text-transform:none">{marca}</span>'


def _rango(filas: list[dict], vacio: str) -> str:
    dias = [n for fila in filas for n in (fila.get("dias_min"), fila.get("dias_max")) if n is not None]
    if not dias:
        return vacio
    menor, mayor = min(dias), max(dias)
    if menor == mayor:
        return f"{menor} día" if menor == 1 else f"{menor} días"
    return f"{menor}–{mayor} días"


def _suma(filas: list[dict], categoria: str | None = None) -> float:
    if categoria is None:
        return round(sum(fila["kg"] for fila in filas), 3)
    return round(sum(fila["kg"] for fila in filas if fila.get("categoria") == categoria), 3)


def _esc(valor) -> str:
    return html.escape(str(valor), quote=True)


def _etiqueta(fila: dict) -> str:
    nombre = fila["corte"]
    if fila.get("categoria") == "aprovechamiento":
        nombre = f"{nombre} · aprovechamiento"
    termico = (fila.get("termico") or "").lower()
    if termico and termico != "varios":
        nombre = f"{nombre} · {termico}"
    return nombre


def _texto_celda(celda: str) -> str:
    return re.sub(r"<[^>]+>", "", celda).strip()


def _es_total(celda: str) -> bool:
    return _texto_celda(celda).lower().startswith("total")


def _es_numero(celda: str) -> bool:
    texto = _texto_celda(celda).replace("\xa0", " ")
    return bool(re.fullmatch(r"[\d.,\s%]+", texto))


def _barra_visual(parte: float, total: float, color: str) -> str:
    ancho = 0 if total <= 0 or parte <= 0 else max(2, min(100, round(100 * parte / total)))
    resto = 100 - ancho
    return (
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
        'style="border-collapse:separate;margin-top:5px;">'
        "<tr>"
        f'<td width="{ancho}%" style="background:{color};height:8px;border-radius:8px 0 0 8px;font-size:0;line-height:0;">&nbsp;</td>'
        f'<td width="{resto}%" style="background:#f0e4df;height:8px;border-radius:0 8px 8px 0;font-size:0;line-height:0;">&nbsp;</td>'
        "</tr></table>"
    )


def _fila_tabla(celdas: list[str], encabezado: bool = False, zebra: bool = False, total: bool = False, tono: str = "claro") -> str:
    etiqueta = "th" if encabezado else "td"
    if encabezado and tono == "oscuro":
        base = (
            "padding:8px 10px;background:#1b4332;color:#fff;font-size:11px;"
            "font-weight:700;border:none;"
        )
    elif encabezado:
        base = (
            "padding:8px 10px;background:#e7efe9;color:#3d5248;font-size:11px;"
            "font-weight:700;border:none;white-space:nowrap;"
        )
    elif total:
        base = (
            "padding:8px 10px;background:#e5f3ea;color:#1b4332;font-size:12.5px;"
            "border-top:1px solid #d5e6db;font-weight:700;"
        )
    else:
        fondo = "#f6faf7" if zebra else "#ffffff"
        base = f"padding:7px 10px;background:{fondo};color:#1c2b24;font-size:12.5px;border-bottom:1px solid #eef3f0;"
    partes = []
    for i, celda in enumerate(celdas):
        alinear = "left" if i == 0 else "right"
        ajuste = "white-space:nowrap;" if _es_numero(celda) else ""
        partes.append(
            f'<{etiqueta} style="{base}text-align:{alinear};{ajuste}">{celda}</{etiqueta}>'
        )
    return "<tr>" + "".join(partes) + "</tr>"


def _tabla(encabezados: list[str], filas: list[list[str]], tono: str = "claro") -> str:
    cabeza = _fila_tabla(encabezados, encabezado=True, tono=tono)
    cuerpo = []
    for i, fila in enumerate(filas):
        cuerpo.append(_fila_tabla(fila, zebra=i % 2 == 1, total=bool(fila) and _es_total(fila[0]), tono=tono))
    tabla = (
        '<table class="datos" width="100%" cellspacing="0" cellpadding="0" '
        'style="border-collapse:collapse;background:#fff;width:100%;">'
        f"<thead>{cabeza}</thead><tbody>{''.join(cuerpo)}</tbody></table>"
    )
    return tabla


def _kpi(titulo: str, valor: str, accion: str, pie: str, fondo: str, tinta: str, accion_color: str, relleno: bool = False, ancho: str = "16.66%", titulo_html: str | None = None) -> str:
    if relleno:
        caja = f"background:{fondo};color:#fff;"
        etiqueta = "color:rgba(255,255,255,.82);"
        accion_estilo = "color:#fff;"
        pie_estilo = "color:rgba(255,255,255,.78);"
    else:
        caja = f"background:{fondo};color:#1c2b24;"
        etiqueta = f"color:{tinta};"
        accion_estilo = f"color:{accion_color};font-weight:700;"
        pie_estilo = "color:#5f6f68;"
    linea = f'<div style="margin-top:1px;font-size:11px;{accion_estilo}">{accion}</div>' if accion else ""
    rotulo = titulo_html if titulo_html is not None else _esc(titulo)
    return f"""
    <td width="{ancho}" valign="top" style="padding:0 3px;">
      <div style="{caja}border-radius:12px;padding:6px 8px 6px;min-height:68px;">
        <div style="font-size:9px;letter-spacing:.04em;text-transform:uppercase;font-weight:700;line-height:1.2;{etiqueta}">{rotulo}</div>
        <div style="margin-top:3px;font-size:18px;line-height:1;font-weight:800;letter-spacing:-.03em;">{_esc(valor)}</div>
        {linea}
        <div style="margin-top:4px;font-size:10px;line-height:1.25;{pie_estilo}">{pie}</div>
      </div>
    </td>"""


def _seccion(kicker: str, titulo: str, bajada: str, salto: bool = False) -> str:
    clase = "seccion salta" if salto else "seccion"
    return f"""
    <section class="{clase}">
      <div class="kicker">{_esc(kicker)}</div>
      <h2>{_esc(titulo)}</h2>
      <p class="bajada">{bajada}</p>
    </section>"""


def _acciones(datos: dict) -> list[dict]:
    vencido = _suma(datos["vencidos"])
    critico = _suma(datos["criticos"])
    preventivo = _suma(datos["preventivos"])
    lote = _suma(datos["lote"])
    filas = []
    if vencido > 0:
        filas.append({
            "horizonte": "Rojo · vencidos",
            "responsable": "Calidad y Cavas",
            "accion": "Segregar el producto vencido, bloquearlo para la venta y documentar la baja o disposición con soporte por lote.",
            "meta": f"{kg(vencido)} kg fuera de la oferta.",
        })
    if critico > 0:
        ritmo = max(1, int(round(critico / 3)))
        filas.append({
            "horizonte": "Naranja · menos de 8 días",
            "responsable": "Jefe de Ventas y Logística",
            "accion": "Llamar hoy a clientes con recibo inmediato, reservar por lote y escalar a las 24 horas el saldo que siga sin pedido.",
            "meta": f"{kg(critico)} kg en 72 h. Ritmo de {kg(ritmo)} kg por día.",
        })
    if preventivo > 0:
        filas.append({
            "horizonte": "Amarillo · más de 8 y menos de 15 días",
            "responsable": "Ventas institucionales y Planeación",
            "accion": "En 48 horas buscar pedidos a precio vigente y dar salida primero a lo que vence antes.",
            "meta": f"{kg(preventivo)} kg con entrega acordada antes de pasar a menos de 8 días.",
        })
    if lote > 0 and datos["lote_fecha"]:
        partes = _repartir(lote, 4)
        texto_semanas = ", ".join(f"{kg(parte)} kg" for parte in partes)
        filas.append({
            "horizonte": "Semanas 1–4 · lote especial",
            "responsable": "Gerencia Comercial y Calidad",
            "accion": "Después de la liberación de Calidad, ofrecer un combo con las dos referencias de mayor peso y cotizar el resto por corte. La rebaja queda condicionada al volumen retirado.",
            "meta": f"{kg(lote)} kg en cuatro semanas: {texto_semanas}.",
        })
    copro = _suma(datos["coproductos"]) if not datos["aviso_coproductos"] else 0
    if copro > 0:
        nombres = [item["producto"] for item in datos["coproductos"] if item["kg"] > 0][:3]
        lista = ", ".join(nombres) if nombres else "los coproductos con saldo"
        filas.append({
            "horizonte": "48 h y semana 1 · coproductos",
            "responsable": "Ejecutivo de subproductos y Logística",
            "accion": f"Pedir ofertas separadas de {lista}. Acordar especificación, destino, flete, pago y frecuencia de retiro.",
            "meta": "Dos ofertas comparables por referencia en 48 h y retiros acordados en siete días.",
        })
    sin_fecha = datos["sano_cortes_sin_fecha"]
    if sin_fecha > 0:
        filas.append({
            "horizonte": "24–48 h · fechas",
            "responsable": "Jefe de Cavas y Control Interno",
            "accion": "Completar fecha de vencimiento, cava y estado térmico de los cortes que hoy figuran sin fecha.",
            "meta": f"{kg(sin_fecha)} kg identificados por lote y vencimiento.",
        })
    return filas


def _repartir(total: float, partes: int) -> list[int]:
    entero = int(round(total))
    base, resto = divmod(entero, partes)
    return [base + (1 if i < resto else 0) for i in range(partes)]


def _lineas_corte(filas: list[dict], base_cortes: float, base_total: float, base_grupo: float) -> list[list[str]]:
    salida = []
    for fila in filas:
        salida.append([
            _esc(_etiqueta(fila)),
            kg(fila["kg"]),
            pct(fila["kg"], base_grupo),
            pct(fila["kg"], base_cortes),
            pct(fila["kg"], base_total),
        ])
    return salida


def _narrar_par(filas: list[dict], base_grupo: float, base_cortes: float, base_total: float) -> str:
    if len(filas) < 2:
        return ""
    primero, segundo = filas[0], filas[1]
    juntos = primero["kg"] + segundo["kg"]
    return (
        f"<strong>{_esc(primero['corte'])}</strong> y <strong>{_esc(segundo['corte'])}</strong> "
        f"suman {kg(juntos)} kg ({pct(juntos, base_grupo)} de la franja, "
        f"{pct(juntos, base_cortes)} de cortes y {pct(juntos, base_total)} del total)."
    )


def _texto_lote(datos: dict, lote_kg: float, cortes: float, total: float, lote_txt: str) -> str:
    codigos = datos.get("lotes") or []
    if codigos:
        base = (
            f"{kg(lote_kg)} kg que siguen en cava de los lotes del lote especial ({lote_txt}). "
            f"Es el {pct(lote_kg, cortes)} de los cortes y el {pct(lote_kg, total)} del peso en cava. "
            "Este indicador se retira cuando esos lotes ya no tengan saldo. "
            "El top se compara contra la referencia de mayor peso."
        )
    else:
        base = (
            f"{kg(lote_kg)} kg con producción o lote del {lote_txt}. "
            f"Es el {pct(lote_kg, cortes)} de los cortes y el {pct(lote_kg, total)} del peso en cava. "
            "El top se compara contra la referencia de mayor peso."
        )
    maduro = datos.get("congelado_maduro_kg") or 0
    desde = datos.get("congelado_maduro_desde")
    hasta = datos.get("congelado_maduro_hasta")
    if lote_kg <= 0 and maduro > 0 and desde and hasta:
        base += (
            f" Esa fecha ya no tiene saldo sin despachar. "
            f"Siguen en cava {kg(maduro)} kg congelados elaborados entre el {fecha_larga(desde)} y el {fecha_larga(hasta)}, fuera de esta campaña."
        )
    return base


def _canales_corrales(datos: dict) -> str:
    canales = datos.get("canales")
    corrales = datos.get("corrales")
    if not canales or not corrales:
        return ""
    total = datos["kg_total"]
    if canales["piezas"]:
        canales_num = f'{canales["piezas"]} · {kg(canales["kg"])} kg'
    else:
        canales_num = "Sin medias canales en cava"
    canales_pie = canales.get("aviso") or f"Propietario Colbeef. No entra en los {kg(total)} kg."
    if corrales["animales"]:
        corrales_num = f'{corrales["animales"]} · {kg(corrales["kg"])} kg en pie'
        nombres = ", ".join(item[0] for item in corrales.get("corrales") or [])
        corrales_pie = corrales.get("aviso") or ("Propietario Colbeef. " + nombres).strip()
    else:
        corrales_num = "0 · sin animales en corral"
        corrales_pie = corrales.get("aviso") or "Propietario Colbeef."
    caja = (
        "border-radius:12px;padding:8px 12px;"
    )
    return f"""
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin-top:10px;"><tr>
    <td width="50%" style="padding-right:6px;"><div style="background:#e7efe9;{caja}">
      <div style="font-size:10px;letter-spacing:.06em;text-transform:uppercase;font-weight:700;color:#1b4332;">Medias canales en inventario</div>
      <div style="font-size:18px;font-weight:800;color:#1b4332;">{_esc(canales_num)}</div>
      <div style="font-size:11px;color:#5f6f68;">{_esc(canales_pie)}</div>
    </div></td>
    <td width="50%" style="padding-left:6px;"><div style="background:#e7f5ee;{caja}">
      <div style="font-size:10px;letter-spacing:.06em;text-transform:uppercase;font-weight:700;color:#1b4332;">Animales en corrales</div>
      <div style="font-size:18px;font-weight:800;color:#1b4332;">{_esc(corrales_num)}</div>
      <div style="font-size:11px;color:#5f6f68;">{_esc(corrales_pie)}</div>
    </div></td>
  </tr></table>"""


def render(datos: dict) -> str:
    total = datos["kg_total"]
    cortes = datos["kg_cortes"]
    vencido = _suma(datos["vencidos"])
    critico = _suma(datos["criticos"])
    preventivo = _suma(datos["preventivos"])
    lote_kg = _suma(datos["lote"])
    yv_kg = _suma(datos.get("yv") or [])
    sano_aprov = round(
        datos["kg_aprovechamientos"]
        - _suma(datos["vencidos"], "aprovechamiento")
        - _suma(datos["criticos"], "aprovechamiento")
        - _suma(datos["preventivos"], "aprovechamiento"),
        3,
    )
    corriente_cortes = datos["sano_cortes_kg"]
    corriente_cava = round(corriente_cortes + max(sano_aprov, 0) + datos["kg_coproductos"], 3)
    fecha_lote = datos["lote_fecha"]
    codigos_lote = datos.get("lotes") or []
    lote_txt = ", ".join(codigos_lote) if codigos_lote else (fecha_larga(fecha_lote) if fecha_lote else "sin fecha configurada")
    mostrar_lote = lote_kg > 0 and bool(codigos_lote)

    if lote_kg > 0 and (vencido > 0 or critico > 0):
        prioridad = "La prioridad es despachar lo naranja, retirar lo rojo y activar la campaña del lote especial."
    elif vencido > 0 or critico > 0:
        prioridad = "La prioridad es despachar lo que tiene menos de 8 días y retirar lo vencido."
    elif lote_kg > 0:
        prioridad = "No hay vencidos ni producto con menos de 8 días. La prioridad comercial es la campaña del lote especial y la salida de lo amarillo."
    else:
        prioridad = "El corte de hoy no tiene vencidos ni producto con menos de 8 días."

    distribucion = [
        ("Cortes de carne", datos["kg_cortes"]),
        ("Subproductos", datos["kg_aprovechamientos"]),
        ("Coproductos", datos["kg_coproductos"]),
    ]
    filas_dist = []
    for nombre, valor in distribucion:
        filas_dist.append([
            f'{_esc(nombre)}{_barra_visual(valor, total, "#1f7a4d")}',
            kg(valor),
            pct(valor, total),
        ])
    filas_dist.append(["<strong>Total general</strong>", f"<strong>{kg(total)}</strong>", "<strong>100,00 %</strong>"])

    base_termico = round(sum(item["kg"] for item in datos["termico"]), 3)
    filas_termico = []
    for item in datos["termico"]:
        filas_termico.append([
            f'{_esc(item["estado"])}{_barra_visual(item["kg"], base_termico, "#1d4f91")}',
            kg(item["kg"]),
            pct(item["kg"], base_termico),
        ])
    filas_termico.append(["<strong>Total general</strong>", f"<strong>{kg(base_termico)}</strong>", "<strong>100,00 %</strong>"])

    semaforo = [
        ("#1f7a4d", "Verde · 15 días o más", corriente_cortes, corriente_cava, "Inventario en orden. Verificar fechas al asignar pedidos."),
    ]
    if mostrar_lote:
        semaforo.append(("#1d4f91", nombre_lote_especial(fecha_lote), _suma(datos["lote"], "cortes"), lote_kg, "Campaña de los lotes señalados. Se retira cuando se acaben."))
    if yv_kg > 0:
        semaforo.append(("#0f6e6e", "Lote YV", yv_kg, yv_kg, "Campaña de los lotes YV. Se queda en el indicador mientras tengan saldo."))
    semaforo.extend([
        ("#b8860b", "Amarillo · más de 8 y menos de 15 días", _suma(datos["preventivos"], "cortes"), preventivo, "Impulso comercial y pedidos programados."),
        ("#c2410c", "Naranja · más de 0 y menos de 8 días", _suma(datos["criticos"], "cortes"), critico, "Liquidación inmediata."),
        ("#9f1239", "Rojo · vencido", _suma(datos["vencidos"], "cortes"), vencido, "Menos de 0 días. Bloqueo y baja por Calidad."),
    ])
    filas_sem = []
    for color, nombre, kg_c, kg_t, decision in semaforo:
        filas_sem.append([
            f'<span style="display:inline-block;width:9px;height:9px;border-radius:9px;background:{color};margin-right:8px;"></span>{_esc(nombre)}',
            kg(kg_c),
            pct(kg_c, cortes),
            kg(kg_t),
            pct(kg_t, total),
            _esc(decision),
        ])
    filas_sem.append([
        "<strong>Total</strong>",
        f"<strong>{kg(cortes)}</strong>",
        "<strong>100,00 %</strong>",
        f"<strong>{kg(total)}</strong>",
        "<strong>100,00 %</strong>",
        "",
    ])

    def bloque_franja(titulo: str, color: str, tinta: str, filas: list[dict], suma: float) -> str:
        detalle = _lineas_corte(filas, cortes, total, suma) if filas else [["Sin saldo en esta franja", "0", "0,00 %", "0,00 %", "0,00 %"]]
        if filas:
            detalle.append(["<strong>Total</strong>", f"<strong>{kg(suma)}</strong>", "<strong>100,00 %</strong>", f"<strong>{pct(suma, cortes)}</strong>", f"<strong>{pct(suma, total)}</strong>"])
        nota = _narrar_par(filas, suma, cortes, total)
        nota_html = f'<div class="llamado" style="background:{color};">{nota}</div>' if nota else ""
        return f"""
        <div class="franja">
          <div class="banda" style="background:{color};">
            <div>
              <div class="banda-titulo" style="color:{tinta};">{_esc(titulo)}</div>
              <div class="banda-meta">{pct(suma, cortes)} de cortes · {pct(suma, total)} del inventario</div>
            </div>
            <div class="banda-kg">{kg(suma)} kg</div>
          </div>
          {_tabla(["Corte", "kg", "% grupo", "% cortes", "% total"], detalle)}
          {nota_html}
        </div>"""

    vencido_filas = []
    for fila in datos["vencidos"]:
        vencido_filas.append([
            _esc(_etiqueta(fila)),
            kg(fila["kg"]),
            pct(fila["kg"], vencido),
            pct(fila["kg"], cortes),
            pct(fila["kg"], total),
        ])
    if vencido_filas:
        vencido_filas.append(["<strong>Total</strong>", f"<strong>{kg(vencido)}</strong>", "<strong>100,00 %</strong>", f"<strong>{pct(vencido, cortes)}</strong>", f"<strong>{pct(vencido, total)}</strong>"])
    else:
        vencido_filas.append(["Sin producto vencido en el corte", "0", "0,00 %", "0,00 %", "0,00 %"])

    top = datos["lote"][:10]
    referencia = top[0]["kg"] if top else 0
    lote_filas = []
    for fila in top:
        lote_filas.append([
            _esc(fila["corte"]),
            _barra_visual(fila["kg"], referencia, "#1d4f91"),
            kg(fila["kg"]),
            pct(fila["kg"], lote_kg),
            pct(fila["kg"], cortes),
            pct(fila["kg"], total),
        ])
    top_kg = _suma(top)
    if top:
        lote_filas.append([
            "<strong>Top 10</strong>", "", f"<strong>{kg(top_kg)}</strong>",
            f"<strong>{pct(top_kg, lote_kg)}</strong>", f"<strong>{pct(top_kg, cortes)}</strong>", f"<strong>{pct(top_kg, total)}</strong>",
        ])

    lote_completo = []
    for fila in datos["lote"]:
        lote_completo.append([
            _esc(fila["corte"]),
            kg(fila["kg"]),
            pct(fila["kg"], lote_kg),
            pct(fila["kg"], cortes),
            pct(fila["kg"], total),
        ])
    if lote_completo:
        lote_completo.append([
            "<strong>Total del lote congelado</strong>", f"<strong>{kg(lote_kg)}</strong>",
            "<strong>100,00 %</strong>", f"<strong>{pct(lote_kg, cortes)}</strong>", f"<strong>{pct(lote_kg, total)}</strong>",
        ])
    else:
        lote_completo.append(["Sin saldo congelado de esta fecha en cava", "0", "0,00 %", "0,00 %", "0,00 %"])

    combo = ""
    if len(datos["lote"]) >= 2:
        a, b = datos["lote"][0], datos["lote"][1]
        juntos = a["kg"] + b["kg"]
        combo = (
            f"Combo de mayor volumen: <strong>{_esc(a['corte'])}</strong> y <strong>{_esc(b['corte'])}</strong>, "
            f"{kg(juntos)} kg ({pct(juntos, lote_kg)} del lote, {pct(juntos, cortes)} de cortes y {pct(juntos, total)} del total). "
            "Calidad confirma trazabilidad, frío y vida útil antes de que Ventas comprometa kilos."
        )

    aprov_filas = []
    for fila in datos["aprovechamientos"]:
        aprov_filas.append([
            _esc(fila["corte"]),
            _esc(fila["termico"]),
            kg(fila["kg"]),
            pct(fila["kg"], datos["kg_aprovechamientos"]),
            pct(fila["kg"], total),
        ])
    if aprov_filas:
        aprov_filas.append([
            "<strong>Total</strong>", "", f"<strong>{kg(datos['kg_aprovechamientos'])}</strong>",
            "<strong>100,00 %</strong>", f"<strong>{pct(datos['kg_aprovechamientos'], total)}</strong>",
        ])
    else:
        aprov_filas.append(["Sin saldo", "—", "0", "0,00 %", "0,00 %"])

    if datos["aviso_coproductos"]:
        copro_html = f'<p style="margin:8px 0 0;font-size:14px;line-height:1.45;color:#9f1239;">{_esc(datos["aviso_coproductos"])}</p>'
    else:
        copro_filas = []
        for item in datos["coproductos"]:
            copro_filas.append([
                f'{_esc(item["producto"])}{_barra_visual(item["kg"], datos["kg_coproductos"], "#1f7a4d")}',
                kg(item["kg"]),
                pct(item["kg"], datos["kg_coproductos"]),
                pct(item["kg"], total),
            ])
        copro_filas.append([
            "<strong>Total</strong>", f"<strong>{kg(datos['kg_coproductos'])}</strong>",
            "<strong>100,00 %</strong>", f"<strong>{pct(datos['kg_coproductos'], total)}</strong>",
        ])
        copro_html = _tabla(["Producto", "kg", "% categoría", "% total"], copro_filas)

    accion_filas = []
    for accion in _acciones(datos):
        accion_filas.append([
            _esc(accion["horizonte"]),
            _esc(accion["responsable"]),
            _esc(accion["accion"]),
            _esc(accion["meta"]),
        ])
    if not accion_filas:
        accion_filas.append(["Sin alerta de evacuación", "Comité", "Mantener la rotación ordinaria y volver a correr el informe en el siguiente corte.", "Inventario en franja sana."])

    generado = datos["generado"]
    if isinstance(generado, datetime):
        hora = generado.strftime("%H:%M")
    else:
        hora = ""
    sin_fecha = datos["sano_cortes_sin_fecha"]
    nota_fecha = ""
    if sin_fecha > 0:
        nota_fecha = f" De los cortes corrientes, {kg(sin_fecha)} kg no tienen fecha de vencimiento en SIRT."

    logo = _logo()
    ancho_kpi = "16.66%"
    tarjeta_lote = _kpi(
        nombre_lote_especial(fecha_lote),
        kg(lote_kg) + " kg",
        "Campaña de congelados",
        pct(lote_kg, cortes) + " de cortes · " + pct(lote_kg, total) + " del total",
        "#e7f0fa",
        "#1d4f91",
        "#1d4f91",
        ancho=ancho_kpi,
        titulo_html=nombre_lote_especial_html(fecha_lote),
    )
    tarjeta_yv = _kpi(
        "Lote YV",
        kg(yv_kg) + " kg",
        "Campaña",
        pct(yv_kg, cortes) + " de cortes · " + pct(yv_kg, total) + " del total",
        "#e7f6f4",
        "#0f6e6e",
        "#0f6e6e",
        ancho=ancho_kpi,
    )
    yv_filas = []
    for fila in datos.get("yv") or []:
        yv_filas.append([
            _esc(fila["corte"]),
            kg(fila["kg"]),
            pct(fila["kg"], yv_kg),
            pct(fila["kg"], cortes),
            pct(fila["kg"], total),
        ])
    if yv_filas:
        yv_filas.append([
            "<strong>Total del lote YV</strong>", f"<strong>{kg(yv_kg)}</strong>",
            "<strong>100,00 %</strong>", f"<strong>{pct(yv_kg, cortes)}</strong>", f"<strong>{pct(yv_kg, total)}</strong>",
        ])
    encontrados = datos.get("lotes_yv") or []
    pedidos = datos.get("lotes_yv_pedidos") or []
    con_saldo = {item["codigo"] for item in encontrados}
    sin_saldo = [codigo for codigo in pedidos if codigo not in con_saldo]
    texto_yv = ""
    if encontrados:
        partes = ", ".join(f'{item["codigo"]} ({kg(item["kg"])} kg)' for item in encontrados)
        texto_yv = f"{kg(yv_kg)} kg de cortes de los lotes YV que siguen en cava: {partes}."
        if sin_saldo:
            texto_yv += " Sin cortes en este indicador: " + ", ".join(sin_saldo) + "."
        texto_yv += " Estos kilos salen del verde para no contarse dos veces. El vencido de estos lotes se queda en rojo."
    bloque_yv = ""
    if yv_kg > 0:
        bloque_yv = f"""
  <tr class="corta"><td>
        {_seccion("Lote YV", "Campaña de los lotes señalados", texto_yv, salto=True)}
  {_tabla(["Corte", "kg", "% lote", "% cortes", "% total"], yv_filas)}
  </td></tr>"""
    bloque_lote = ""
    if mostrar_lote:
        bloque_lote = f"""
  <tr class="corta"><td>
        {_seccion(nombre_lote_especial(fecha_lote), "Campaña de los lotes señalados", _texto_lote(datos, lote_kg, cortes, total, lote_txt), salto=True)}
  {_tabla(["Corte", "Volumen relativo", "kg", "% lote", "% cortes", "% total"], lote_filas or [["Sin saldo", "", "0", "0,00 %", "0,00 %", "0,00 %"]])}
  <p class="bajada">{combo}</p>
  {_seccion(nombre_lote_especial(fecha_lote), "Composición completa", "Orden de mayor a menor. Estos kilos salen del resto de las franjas para no contarse dos veces. El indicador desaparece cuando estos lotes ya no tengan saldo.")}
  {_tabla(["Referencia", "kg", "% lote", "% cortes", "% total"], lote_completo)}
  </td></tr>"""

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>PORTAFOLIO COMERCIAL - VITRINA COLBEEF · Comité Gerencial y de Ventas</title>
  <style>
    @page {{
      size: A4 landscape;
      margin: 10mm 11mm 12mm 11mm;
      @bottom-right {{
        content: counter(page) " / " counter(pages);
        font-family: "Segoe UI", Calibri, Arial, sans-serif;
        font-size: 9pt;
        color: #6b7a73;
      }}
    }}
    * {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
    body {{ margin: 0; background: #ffffff; color: #1c2b24; font-family: Segoe UI, Calibri, Arial, sans-serif; }}
    table.hoja {{ width: 100%; border-collapse: collapse; }}
    table.hoja > thead {{ display: table-header-group; }}
    table.hoja > tfoot {{ display: table-footer-group; }}
    table.hoja > thead > tr > td {{ padding: 0 0 12px; background: #ffffff; }}
    table.datos {{ width: 100%; border-collapse: collapse; margin: 0 0 8px; border: 1px solid #dbe6df; }}
    table.datos thead {{ display: table-header-group; }}
    table.datos tr {{ break-inside: avoid; page-break-inside: avoid; }}
    .marca {{ width: 100%; border-collapse: collapse; border-bottom: 1px solid #e3ebe6; }}
    .marca td {{ padding: 0 0 8px; vertical-align: middle; background: #ffffff; }}
    .marca img {{ display: block; height: 32px; width: auto; max-height: 32px; }}
    .marca .comite {{ font-size: 11px; letter-spacing: .14em; text-transform: uppercase; color: #5c6b66; font-weight: 700; text-align: right; }}
    .marca-pie {{ display: flex; justify-content: space-between; gap: 12px; border-top: 1px solid #e3ebe6; padding-top: 6px; font-size: 9px; color: #6b7a73; }}
    .seccion, .banda, .bloque-titulo {{ break-after: avoid; page-break-after: avoid; }}
    .seccion {{ margin: 4px 0 8px; break-inside: avoid; page-break-inside: avoid; }}
    .kicker {{ font-size: 11px; letter-spacing: .12em; text-transform: uppercase; color: #1f7a4d; font-weight: 800; }}
    h2 {{ margin: 2px 0 0; font-size: 26px; line-height: 1.1; font-weight: 800; color: #1b3a32; }}
    .bajada {{ margin: 6px 0 0; font-size: 13.5px; line-height: 1.45; color: #4e5e56; }}
    .bloque-titulo {{ margin: 14px 0 4px; font-size: 18px; font-weight: 800; color: #1b3a32; }}
    .bloque-ayuda {{ margin: 0 0 8px; font-size: 12px; color: #5f6f68; }}
    .franja {{ margin: 0 0 16px; }}
    .banda {{ display: flex; justify-content: space-between; align-items: center; gap: 16px; border-radius: 12px; padding: 12px 16px; margin: 0 0 8px; }}
    .banda-titulo {{ font-size: 16px; font-weight: 800; }}
    .banda-meta {{ margin-top: 2px; font-size: 12px; color: #5f6f68; }}
    .banda-kg {{ font-size: 26px; line-height: 1; font-weight: 800; color: #1b3a32; white-space: nowrap; }}
    .llamado {{ margin-top: 8px; padding: 12px 14px; border-radius: 12px; font-size: 13px; line-height: 1.45; color: #24312c; }}
    .conciliacion {{ margin-top: 8px; padding: 8px 12px; background: #e7f5ee; border-radius: 12px; font-size: 12.5px; line-height: 1.35; color: #1c2b24; break-inside: avoid; page-break-inside: avoid; }}
    .nota {{ margin-top: 14px; padding: 14px 16px; background: #e7f5ee; border-radius: 12px; color: #1c2b24; font-size: 13px; line-height: 1.5; break-inside: avoid; page-break-inside: avoid; }}
    .reglas {{ margin-top: 12px; font-size: 11px; line-height: 1.45; color: #6b7a73; }}
  </style>
</head>
<body>
<table class="hoja">
  <thead><tr><td>
    <table class="marca">
      <tr>
        <td><img src="{logo}" alt="Colbeef" height="32"></td>
        <td class="comite">Comité gerencial y de ventas</td>
      </tr>
    </table>
  </td></tr></thead>
  <tfoot><tr><td>
    <footer class="marca-pie">
      <span>COLBEEF / Portafolio comercial</span>
      <span>Elaborado el {fecha_larga(datos["hoy"])}{(" · " + hora) if hora else ""}</span>
    </footer>
  </td></tr></tfoot>
  <tbody>
  <tr><td>
  <section>
    <div class="kicker">Panorama general</div>
    <h2>PORTAFOLIO COMERCIAL - VITRINA COLBEEF</h2>
    <p class="bajada">{_esc(prioridad)}</p>
  </section>
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin-top:12px;"><tr>
    {_kpi("Inventario consolidado", kg(total) + " kg", "", "100,00 % del peso en cava", "#1b4332", "#ffffff", "#ffffff", True, ancho_kpi)}
    {tarjeta_lote}
    {tarjeta_yv}
    {_kpi("Amarillo · más de 8 y menos de 15 días", kg(preventivo) + " kg", "Impulso comercial", pct(preventivo, cortes) + " de cortes · " + pct(preventivo, total) + " del total", "#f8f1d4", "#8a6a12", "#8a6a12", ancho=ancho_kpi)}
    {_kpi("Naranja · menos de 8 días", kg(critico) + " kg", "Liquidación inmediata", pct(critico, cortes) + " de cortes · " + pct(critico, total) + " del total", "#f8e8dc", "#c45c26", "#b42318", ancho=ancho_kpi)}
    {_kpi("Rojo · vencido", kg(vencido) + " kg", "Retiro de venta", pct(vencido, cortes) + " de cortes · " + pct(vencido, total) + " del total", "#fdecee", "#b42318", "#b42318", ancho=ancho_kpi)}
  </tr></table>
  {_canales_corrales(datos)}
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin-top:8px;"><tr>
    <td width="50%" valign="top" style="padding-right:10px;">
      <div class="bloque-titulo">Distribución por producto</div>
      <div class="bloque-ayuda">Cada barra se lee contra el total de la cava.</div>
      {_tabla(["Categoría o estado", "kg", "% del total"], filas_dist)}
    </td>
    <td width="50%" valign="top" style="padding-left:10px;">
      <div class="bloque-titulo">Estado térmico identificado</div>
      <div class="bloque-ayuda">Congelado y refrigerado salen de la conservación registrada en SIRT. Los coproductos no entran en este cuadro.</div>
      {_tabla(["Categoría o estado", "kg", "% del total"], filas_termico)}
    </td>
  </tr></table>
  <div class="conciliacion">
    <strong>Conciliación del peso en cava.</strong>
    Cortes {kg(cortes)} kg ({pct(cortes, total)}). Subproductos {kg(datos["kg_aprovechamientos"])} kg ({pct(datos["kg_aprovechamientos"], total)}). Coproductos {kg(datos["kg_coproductos"])} kg ({pct(datos["kg_coproductos"], total)}).
    Corte del {fecha_larga(datos["hoy"])}{(" · " + hora) if hora else ""}.
  </div>
  </td></tr>
  <tr class="corta"><td>
        {_seccion("Alertas y prioridades", "Semáforo de rotación", "Verde: 15 días o más. Amarillo: más de 8 y menos de 15. Naranja: más de 0 y menos de 8. Rojo: 0 días o menos, ya vencido. El verde de toda la cava suma esos cortes, los subproductos en la misma franja y los coproductos." + nota_fecha, salto=True)}
  {_tabla(["Estado", "kg en cortes", "% cortes", "kg en cava", "% del total", "Decisión"], filas_sem)}
  {_seccion("Alertas y prioridades", "Vencidos que salen de la oferta", "Calidad y Cavas segregan, bloquean la venta y documentan la baja.")}
  {_tabla(["Corte y condición", "kg", "% de vencidos", "% de cortes", "% del total"], vencido_filas)}
  </td></tr>
  <tr class="corta"><td>
  {_seccion("Alertas y prioridades", "Qué cortes vender primero", f"Naranja y amarillo suman {kg(critico + preventivo)} kg ({pct(critico + preventivo, cortes)} de cortes y {pct(critico + preventivo, total)} del inventario).", salto=True)}
  {bloque_franja("Naranja · más de 0 y menos de 8 días", "#f8e8dc", "#c45c26", datos["criticos"], critico)}
  {bloque_franja("Amarillo · más de 8 y menos de 15 días", "#f8f1d4", "#8a6a12", datos["preventivos"], preventivo)}
  </td></tr>
  {bloque_lote}
  {bloque_yv}
  <tr class="corta"><td>
  {_seccion("Subproductos y coproductos", "Qué se puede ofrecer por referencia", "Los subproductos salen de SIRT. Los coproductos son el stock real del Inventario de Subproductos. Carne industrial se muestra también en cero.", salto=True)}
  <div class="banda" style="background:#e7f5ee;">
    <div>
      <div class="banda-titulo" style="color:#1b4332;">Subproductos</div>
      <div class="banda-meta">{pct(datos["kg_aprovechamientos"], datos["kg_aprovechamientos"])} de la categoría · {pct(datos["kg_aprovechamientos"], total)} del total</div>
    </div>
    <div class="banda-kg">{kg(datos["kg_aprovechamientos"])} kg</div>
  </div>
  {_tabla(["Producto", "Estado", "kg", "% categoría", "% total"], aprov_filas)}
  <div class="banda" style="background:#e7f0fa;margin-top:16px;">
    <div>
      <div class="banda-titulo" style="color:#1d4f91;">Coproductos</div>
      <div class="banda-meta">{pct(datos["kg_coproductos"], datos["kg_coproductos"])} de la categoría · {pct(datos["kg_coproductos"], total)} del total</div>
    </div>
    <div class="banda-kg">{kg(datos["kg_coproductos"])} kg</div>
  </div>
  {copro_html}
  </td></tr>
  <tr class="corta"><td>
        {_seccion("Plan de acción", "Plazos, responsables y protección del margen", "Se pide al comité aprobar las metas de despacho y el piso de contribución por referencia y canal.", salto=True)}
  {_tabla(["Horizonte y frente", "Responsable", "Siguiente acción", "Meta propuesta"], accion_filas, tono="oscuro")}
  <div class="nota">
    <strong>Piso de precio por referencia y canal · COP/kg.</strong>
    Precio neto mínimo = costo del producto + gastos variables del despacho + contribución mínima aprobada.
    Finanzas incorpora una sola vez flete, empaque y comisiones. Ventas compara ese piso con el precio después de descuentos y escala a Gerencia las excepciones.
    Este corte trae kilos y ventanas de vencimiento. El piso en pesos no se calcula aquí: lo fija el comité.
    <div class="reglas">
      Regla de stock: solo el propietario COLBEEF S.A.S, con todo su inventario en cava. Última caja sin fecha de despacho. Congelado de los últimos {datos["dias_inventario"]} días. Refrigerado de los últimos {datos["dias_refrigerado"]} días. El lote especial usa solo los lotes señalados y se retira cuando ya no tienen saldo.
      Coproductos: stock real del Inventario de Subproductos. El ingreso y el ajuste suman; la salida y la merma restan.
      Las participaciones se redondean a dos decimales y los kilos al entero más cercano.
      Este mensaje se envía automáticamente desde SIRT Colbeef.
    </div>
  </div>
  </td></tr>
  </tbody>
</table>
</body>
</html>"""


def texto_plano(datos: dict) -> str:
    total = datos["kg_total"]
    lineas = [
        f"PORTAFOLIO COMERCIAL - VITRINA COLBEEF · {fecha_larga(datos['hoy'])}",
        f"Total {kg(total)} kg.",
        f"Cortes {kg(datos['kg_cortes'])} kg. Subproductos {kg(datos['kg_aprovechamientos'])} kg. Coproductos {kg(datos['kg_coproductos'])} kg.",
        f"Rojo {_suma(datos['vencidos']):.0f} kg. Naranja {_suma(datos['criticos']):.0f} kg. Amarillo {_suma(datos['preventivos']):.0f} kg. Lote especial {_suma(datos['lote']):.0f} kg.",
        "El informe completo va adjunto en PDF.",
        "SIRT Colbeef. Este mensaje se envía automáticamente.",
    ]
    if datos["aviso_coproductos"]:
        lineas.append(datos["aviso_coproductos"])
    return "\n".join(lineas)
