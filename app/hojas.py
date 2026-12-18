"""Resumen de una hoja y estudio de compensación, con el mismo diseño ya aprobado."""

from __future__ import annotations

from collections import defaultdict

from app.informe import _esc, _logo, fecha_larga, kg, nombre_lote_especial, nombre_lote_especial_html, pct
from app.vitrina import clave_nombre, ficha_tecnica


def _porcentajes(valores: list[int]) -> list[str]:
    total = sum(valores)
    if total <= 0:
        return ["0,00 %"] * len(valores)
    exactos = [valor * 10000 / total for valor in valores]
    pisos = [int(item) for item in exactos]
    resto = 10000 - sum(pisos)
    orden = sorted(range(len(valores)), key=lambda i: (exactos[i] - pisos[i], valores[i]), reverse=True)
    for i in range(resto):
        pisos[orden[i]] += 1
    return [f"{entero // 100},{entero % 100:02d} %" for entero in pisos]


def _nombres(filas: list[dict]) -> list[dict]:
    totales: dict[str, float] = defaultdict(float)
    for fila in filas:
        totales[fila["corte"]] += fila["kg"]
    lineas = [{"corte": nombre, "kg": round(peso, 3)} for nombre, peso in totales.items() if peso > 0]
    lineas.sort(key=lambda item: (-item["kg"], item["corte"]))
    return lineas


def _top(filas: list[dict], limite: int, resto: str) -> list[dict]:
    if len(filas) <= limite:
        return filas
    cabeza = filas[:limite]
    otros = round(sum(item["kg"] for item in filas[limite:]), 3)
    return cabeza + [{"corte": resto, "kg": otros}]


def _filas_kg(filas: list[dict]) -> str:
    if not filas:
        return (
            '<tr><td style="padding:1px 6px;font-size:12px;">Sin saldo</td>'
            '<td style="padding:1px 6px;font-size:12px;text-align:right;">0</td></tr>'
        )
    partes = []
    for i, fila in enumerate(filas):
        fondo = "#f6faf7" if i % 2 else "#ffffff"
        partes.append(
            f'<tr><td style="padding:1px 6px;background:{fondo};font-size:12px;">{_esc(fila["corte"])}</td>'
            f'<td style="padding:1px 6px;background:{fondo};font-size:12px;text-align:right;">{kg(fila["kg"])}</td></tr>'
        )
    return "".join(partes)


def _banda(titulo: str, meta: str, kilos: str, fondo: str, tinta: str) -> str:
    return (
        f'<div class="banda" style="background:{fondo};"><div>'
        f'<div class="banda-titulo" style="color:{tinta};">{titulo}</div>'
        f'<div class="banda-meta">{meta}</div></div>'
        f'<div class="banda-kg" style="color:{tinta};">{kilos}</div></div>'
    )


def _tarjeta(ancho: str, fondo: str, tinta: str, titulo: str, valor: str, pie: str, pad: str, titulo_html: str | None = None) -> str:
    rotulo = titulo_html if titulo_html is not None else _esc(titulo)
    return f"""<td width="{ancho}" style="{pad}"><div style="background:{fondo};color:{tinta};border-radius:12px;padding:4px 6px;">
    <div style="font-size:8.5px;letter-spacing:.04em;text-transform:uppercase;font-weight:700;line-height:1.15;">{rotulo}</div>
    <div style="font-size:16px;font-weight:800;line-height:1.1;">{valor}</div>
    <div style="font-size:9px;line-height:1.2;">{pie}</div>
  </div></td>"""


def render_resumen(datos: dict) -> str:
    total = datos["kg_total"]
    cortes = datos["kg_cortes"]
    sub = datos["kg_aprovechamientos"]
    copro = datos["kg_coproductos"]
    from app.informe import _suma

    vencido = _suma(datos["vencidos"])
    critico = _suma(datos["criticos"])
    preventivo = _suma(datos["preventivos"])
    lote_kg = _suma(datos["lote"])
    yv_kg = _suma(datos.get("yv") or [])
    termico = datos["termico"]
    base_termico = round(sum(item["kg"] for item in termico), 3)
    hora = datos["generado"].strftime("%H:%M")
    canales = datos["canales"]
    corrales = datos["corrales"]

    if lote_kg > 0 and (vencido > 0 or critico > 0):
        prioridad = "Prioridad: despachar lo naranja, retirar lo rojo y activar el lote especial."
    elif vencido > 0 or critico > 0:
        prioridad = "Prioridad: despachar lo naranja y retirar lo rojo."
    elif lote_kg > 0:
        prioridad = "Prioridad: activar la campaña del lote especial."
    else:
        prioridad = "Sin vencidos ni producto con menos de 8 días."

    def dist(nombre: str, valor: float, zebra: bool, total_fila: bool = False) -> str:
        fondo = "#e5f3ea" if total_fila else ("#f6faf7" if zebra else "#ffffff")
        peso = "font-weight:700;" if total_fila else ""
        return (
            f'<tr><td style="padding:1px 6px;background:{fondo};{peso}">{nombre}</td>'
            f'<td style="padding:1px 6px;background:{fondo};text-align:right;{peso}">{kg(valor)}</td>'
            f'<td style="padding:1px 6px;background:{fondo};text-align:right;{peso}">{pct(valor, total)}</td></tr>'
        )

    filas_termico = []
    for i, item in enumerate(termico):
        fondo = "#f6faf7" if i % 2 else "#ffffff"
        filas_termico.append(
            f'<tr><td style="padding:1px 6px;background:{fondo};">{_esc(item["estado"])}</td>'
            f'<td style="padding:1px 6px;background:{fondo};text-align:right;">{kg(item["kg"])}</td>'
            f'<td style="padding:1px 6px;background:{fondo};text-align:right;">{pct(item["kg"], base_termico)}</td></tr>'
        )
    filas_termico.append(
        f'<tr><td style="padding:1px 6px;background:#e5f3ea;font-weight:700;">Total térmico</td>'
        f'<td style="padding:1px 6px;background:#e5f3ea;text-align:right;font-weight:700;">{kg(base_termico)}</td>'
        f'<td style="padding:1px 6px;background:#e5f3ea;text-align:right;font-weight:700;">100,00 %</td></tr>'
    )

    if canales["piezas"]:
        canales_num = f'{canales["piezas"]} <span style="font-size:12px;">{kg(canales["kg"])} kg</span>'
        canales_pie = f'Propietario Colbeef. No entra en los {kg(total)} kg.'
    else:
        canales_num = "Sin medias canales en cava"
        canales_pie = f'Propietario Colbeef. No entra en los {kg(total)} kg.'
    if canales.get("aviso"):
        canales_pie = canales["aviso"]

    if corrales["animales"]:
        corrales_num = f'{corrales["animales"]} <span style="font-size:12px;">{kg(corrales["kg"])} kg en pie</span>'
        nombres = [item[0] for item in corrales["corrales"]]
        corrales_pie = "Propietario Colbeef. " + ", ".join(nombres)
    else:
        corrales_num = '0 <span style="font-size:12px;">sin animales en corral</span>'
        corrales_pie = "Propietario Colbeef."
    if corrales.get("aviso"):
        corrales_pie = corrales["aviso"]

    copro_txt = " · ".join(f'{_esc(item["producto"])} {kg(item["kg"])}' for item in datos["coproductos"]) or "Sin saldo de coproductos."
    logo = _logo()
    fecha_lote = datos.get("lote_fecha")
    ancho = "16.66%"
    pad = "padding:0 3px;"

    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<title>PORTAFOLIO COMERCIAL - VITRINA COLBEEF · Resumen</title>
<style>
  @page {{ size: A4 landscape; margin: 5mm 8mm 7mm 8mm;
    @bottom-right {{ content: counter(page) " / " counter(pages); font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 9pt; color: #6b7a73; }}
  }}
  * {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  body {{ margin: 0; background: #fff; color: #1c2b24; font-family: Segoe UI, Calibri, Arial, sans-serif; }}
  table.datos {{ width: 100%; border-collapse: collapse; margin: 0; border: 1px solid #dbe6df; }}
  table.datos th {{ padding: 1px 6px; background: #e7efe9; color: #3d5248; font-size: 11px; }}
  .marca {{ width: 100%; border-collapse: collapse; border-bottom: 1px solid #e3ebe6; }}
  .marca td {{ padding: 0 0 4px; background: #fff; vertical-align: middle; }}
  .marca img {{ height: 26px; }}
  .comite {{ font-size: 11px; letter-spacing: .14em; text-transform: uppercase; color: #5c6b66; font-weight: 700; text-align: right; }}
  .kicker {{ font-size: 11px; letter-spacing: .12em; text-transform: uppercase; color: #1f7a4d; font-weight: 800; }}
  h2 {{ margin: 1px 0 0; font-size: 20px; color: #1b3a32; }}
  .bajada {{ margin: 2px 0 0; font-size: 12px; color: #4e5e56; }}
  .bloque-titulo {{ margin: 3px 0 1px; font-size: 13px; font-weight: 800; color: #1b3a32; }}
  .bloque-ayuda {{ margin: 2px 0 0; font-size: 11px; color: #5f6f68; }}
  .banda {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; border-radius: 10px; padding: 3px 8px; margin: 0 0 2px; }}
  .banda-titulo {{ font-size: 13px; font-weight: 800; }}
  .banda-meta {{ font-size: 11px; color: #5f6f68; }}
  .banda-kg {{ font-size: 16px; font-weight: 800; white-space: nowrap; }}
  .pie {{ display: flex; justify-content: space-between; border-top: 1px solid #e3ebe6; margin-top: 4px; padding-top: 3px; font-size: 9px; color: #6b7a73; }}
</style></head><body>
<table class="marca"><tr>
  <td><img src="{logo}" alt="Colbeef"></td>
  <td class="comite">Comité gerencial y de ventas</td>
</tr></table>
<div class="kicker" style="margin-top:4px;">Panorama general · resumen</div>
<h2>PORTAFOLIO COMERCIAL - VITRINA COLBEEF</h2>
<p class="bajada">Corte del {fecha_larga(datos["hoy"])} · {hora}. {_esc(prioridad)} Los coproductos no entran en el estado térmico.</p>
<table role="presentation" width="100%" style="margin-top:6px;"><tr>
  {_tarjeta(ancho, "#1b4332", "#fff", "Inventario consolidado", f"{kg(total)} kg", "100,00 % del peso en cava", pad)}
  {_tarjeta(ancho, "#e7f0fa", "#1d4f91", nombre_lote_especial(fecha_lote), f"{kg(lote_kg)} kg", f"{pct(lote_kg, cortes)} de cortes · {pct(lote_kg, total)} del total", pad, nombre_lote_especial_html(fecha_lote))}
  {_tarjeta(ancho, "#e7f6f4", "#0f6e6e", "Lote YV", f"{kg(yv_kg)} kg", f"{pct(yv_kg, cortes)} de cortes · {pct(yv_kg, total)} del total", pad)}
  {_tarjeta(ancho, "#f8f1d4", "#8a6a12", "Amarillo · más de 8 y menos de 15 días", f"{kg(preventivo)} kg", f"{pct(preventivo, cortes)} de cortes · {pct(preventivo, total)} del total", pad)}
  {_tarjeta(ancho, "#f8e8dc", "#c45c26", "Naranja · menos de 8 días", f"{kg(critico)} kg", f"{pct(critico, cortes)} de cortes · {pct(critico, total)} del total", pad)}
  {_tarjeta(ancho, "#fdecee", "#b42318", "Rojo · vencido", f"{kg(vencido)} kg", f"{pct(vencido, cortes)} de cortes · {pct(vencido, total)} del total", pad)}
</tr></table>
<table role="presentation" width="100%" style="margin-top:4px;"><tr>
  <td width="50%" style="padding-right:6px;"><div style="background:#e7efe9;border-radius:12px;padding:5px 8px;">
    <div style="font-size:10px;letter-spacing:.06em;text-transform:uppercase;font-weight:700;color:#1b4332;">Medias canales en inventario</div>
    <div style="font-size:18px;font-weight:800;color:#1b4332;">{canales_num}</div>
    <div style="font-size:11px;color:#5f6f68;">{_esc(canales_pie)}</div>
  </div></td>
  <td width="50%" style="padding-left:6px;"><div style="background:#e7f5ee;border-radius:12px;padding:5px 8px;">
    <div style="font-size:10px;letter-spacing:.06em;text-transform:uppercase;font-weight:700;color:#1b4332;">Animales en corrales</div>
    <div style="font-size:18px;font-weight:800;color:#1b4332;">{corrales_num}</div>
    <div style="font-size:11px;color:#5f6f68;">{_esc(corrales_pie)}</div>
  </div></td>
</tr></table>
<table role="presentation" width="100%" style="margin-top:4px;"><tr>
  <td width="50%" style="padding-right:8px;vertical-align:top;">
    <div class="bloque-titulo">Distribución por producto</div>
    <table class="datos"><thead><tr><th style="text-align:left;">Categoría</th><th style="text-align:right;">kg</th><th style="text-align:right;">% del total</th></tr></thead><tbody>
      {dist("Cortes de carne", cortes, False)}
      {dist("Subproductos", sub, True)}
      {dist("Coproductos", copro, False)}
      {dist("Total general", total, False, True)}
    </tbody></table>
  </td>
  <td width="50%" style="padding-left:8px;vertical-align:top;">
    <div class="bloque-titulo">Estado térmico identificado</div>
    <table class="datos"><thead><tr><th style="text-align:left;">Categoría</th><th style="text-align:right;">kg</th><th style="text-align:right;">% del térmico</th></tr></thead><tbody>
      {''.join(filas_termico)}
    </tbody></table>
    <p class="bloque-ayuda">Los {kg(copro)} kg de coproductos quedan fuera de este cuadro.</p>
  </td>
</tr></table>
<div class="bloque-titulo">Qué hay que mover</div>
<table role="presentation" width="100%"><tr>
  <td width="33%" style="padding-right:6px;vertical-align:top;">
    {_banda("Rojo · retiro", "0 días o menos", f"{kg(vencido)} kg", "#fdecee", "#b42318")}
    <table class="datos"><thead><tr><th style="text-align:left;">Producto</th><th style="text-align:right;">kg</th></tr></thead><tbody>{_filas_kg(_top(_nombres(datos["vencidos"]), 3, "Resto del rojo"))}</tbody></table>
    <div style="margin-top:4px;">{_banda("Naranja · liquidar", "Más de 0 y menos de 8 días", f"{kg(critico)} kg", "#f8e8dc", "#c45c26")}</div>
    <table class="datos"><thead><tr><th style="text-align:left;">Producto</th><th style="text-align:right;">kg</th></tr></thead><tbody>{_filas_kg(_top(_nombres(datos["criticos"]), 4, "Resto del naranja"))}</tbody></table>
  </td>
  <td width="33%" style="padding:0 6px;vertical-align:top;">
    {_banda("Amarillo · impulsar", "Más de 8 y menos de 15 días", f"{kg(preventivo)} kg", "#f8f1d4", "#8a6a12")}
    <table class="datos"><thead><tr><th style="text-align:left;">Producto</th><th style="text-align:right;">kg</th></tr></thead><tbody>{_filas_kg(_top(_nombres(datos["preventivos"]), 4, "Resto del amarillo"))}</tbody></table>
    <div style="margin-top:4px;">{_banda("Subproductos", "Fuera de los coproductos", f"{kg(sub)} kg", "#e7f5ee", "#1b4332")}</div>
    <table class="datos"><thead><tr><th style="text-align:left;">Producto</th><th style="text-align:right;">kg</th></tr></thead><tbody>{_filas_kg(_top(_nombres(datos["aprovechamientos"]), 4, "Resto de subproductos"))}</tbody></table>
  </td>
  <td width="34%" style="padding-left:6px;vertical-align:top;">
    {_banda(nombre_lote_especial(fecha_lote), "Cinco cortes de mayor peso", f"{kg(lote_kg)} kg", "#e7f0fa", "#1d4f91")}
    <table class="datos"><thead><tr><th style="text-align:left;">Producto</th><th style="text-align:right;">kg</th></tr></thead><tbody>{_filas_kg(_top(_nombres(datos["lote"]), 5, "Resto del lote"))}</tbody></table>
    <div style="margin-top:4px;">{_banda("Coproductos", "Inventario de Subproductos", f"{kg(copro)} kg", "#e7f0fa", "#1d4f91")}</div>
    <p class="bloque-ayuda" style="margin:0;color:#1c2b24;font-size:12px;">{copro_txt}</p>
  </td>
</tr></table>
<footer class="pie"><span>COLBEEF / Portafolio comercial · Resumen</span><span>Elaborado el {fecha_larga(datos["hoy"])} · {hora}</span></footer>
</body></html>"""


def _tabla_doble(cortes: list[tuple[str, int]], total: int) -> str:
    ranked = sorted(cortes, key=lambda item: (-item[1], item[0]))
    orden = list(enumerate(ranked, start=1))
    mitad = (len(orden) + 1) // 2
    izquierda, derecha = orden[:mitad], orden[mitad:]
    porcentajes = {
        nombre: texto
        for (nombre, _peso), texto in zip(ranked, _porcentajes([peso for _nombre, peso in ranked]))
    }
    filas = []
    for i in range(mitad):
        clase = "par" if i % 2 == 0 else "impar"
        izq = izquierda[i]
        numero, (nombre, peso) = izq[0], izq[1]
        celda_izq = (
            f'<td class="item">{numero}</td><td>{_esc(nombre)}</td>'
            f'<td style="text-align:right">{kg(peso)}</td><td style="text-align:right">{porcentajes[nombre]}</td>'
        )
        if i < len(derecha):
            der = derecha[i]
            n2, (nombre2, peso2) = der[0], der[1]
            celda_der = (
                f'<td class="item">{n2}</td><td>{_esc(nombre2)}</td>'
                f'<td style="text-align:right">{kg(peso2)}</td><td style="text-align:right">{porcentajes[nombre2]}</td>'
            )
        else:
            celda_der = "<td></td><td></td><td></td><td></td>"
        filas.append(f'<tr class="{clase}">{celda_izq}{celda_der}</tr>')
    filas.append(
        f'<tr class="total"><td></td><td>Total</td><td style="text-align:right">{kg(total)}</td>'
        f'<td style="text-align:right">100 %</td><td></td><td></td><td></td><td></td></tr>'
    )
    return (
        '<table class="datos compacta"><thead><tr>'
        '<th class="item">Ítem</th><th>Corte</th><th style="text-align:right;">Kg</th><th style="text-align:right;">%</th>'
        '<th class="item">Ítem</th><th>Corte</th><th style="text-align:right;">Kg</th><th style="text-align:right;">%</th>'
        f'</tr></thead><tbody>{"".join(filas)}</tbody></table>'
    )


def compensacion(datos: dict) -> dict:
    inventario = {clave_nombre(item["corte"]): item for item in datos["cortes_nombre"]}
    ficha = []
    usadas = set()
    for nombre, _peso_res in ficha_tecnica():
        clave = clave_nombre(nombre)
        usadas.add(clave)
        item = inventario.get(clave)
        kilos = item["kg"] if item else 0.0
        ficha.append((nombre, int(round(kilos))))
    especifica = [
        (item["corte"], int(round(item["kg"])))
        for item in datos["cortes_nombre"]
        if clave_nombre(item["corte"]) not in usadas and round(item["kg"]) > 0
    ]
    especifica.sort(key=lambda item: (-item[1], item[0]))
    menores = [(nombre, peso) for nombre, peso in ficha if peso < 200]
    mayores = [(nombre, peso) for nombre, peso in ficha if peso >= 200]
    mayores.sort(key=lambda item: (-item[1], item[0]))
    kg_ficha = sum(peso for _nombre, peso in ficha)
    kg_menor = sum(peso for _nombre, peso in menores)
    kg_mayor = sum(peso for _nombre, peso in mayores)
    kg_especifica = sum(peso for _nombre, peso in especifica)
    una_res = int(round(sum(peso for _nombre, peso in ficha_tecnica())))
    reses = int(round(kg_ficha / una_res)) if una_res else 0
    reses_10 = int(round(reses * 0.10))
    reses_90 = reses - reses_10
    return {
        "ficha": ficha,
        "menores": menores,
        "mayores": mayores,
        "especifica": especifica,
        "kg_ficha": kg_ficha,
        "kg_menor": kg_menor,
        "kg_mayor": kg_mayor,
        "kg_especifica": kg_especifica,
        "kg_cortes": kg_ficha + kg_especifica,
        "una_res": una_res,
        "reses": reses,
        "reses_10": reses_10,
        "reses_90": reses_90,
    }


def render_compensacion(datos: dict) -> str:
    estudio = compensacion(datos)
    hora = datos["generado"].strftime("%H:%M")
    logo = _logo()
    mayores = estudio["mayores"]
    especifica = estudio["especifica"]
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<title>PORTAFOLIO COMERCIAL - VITRINA COLBEEF · Compensación</title>
<style>
  @page {{ size: A4 landscape; margin: 7mm 9mm 8mm 9mm;
    @bottom-right {{ content: counter(page) " / " counter(pages); font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 9pt; color: #6b7a73; }}
  }}
  * {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; box-sizing: border-box; }}
  body {{ margin: 0; background: #fff; color: #1c2b24; font-family: Segoe UI, Calibri, Arial, sans-serif; }}
  .marca {{ width: 100%; border-collapse: collapse; border-bottom: 2px solid #1b4332; }}
  .marca td {{ padding: 0 0 5px; background: #fff; vertical-align: middle; }}
  .marca img {{ height: 26px; }}
  .comite {{ font-size: 11px; letter-spacing: .14em; text-transform: uppercase; color: #5c6b66; font-weight: 700; text-align: right; }}
  .kicker {{ margin-top: 6px; font-size: 11px; letter-spacing: .12em; text-transform: uppercase; color: #1f7a4d; font-weight: 800; }}
  h2 {{ margin: 0; font-size: 20px; color: #1b3a32; }}
  .bajada {{ margin: 2px 0 2px; font-size: 11.5px; line-height: 1.3; color: #4e5e56; }}
  .paso {{ display: flex; align-items: center; gap: 8px; margin: 8px 0 4px; }}
  .paso .n {{ width: 18px; height: 18px; border-radius: 50%; background: #1b4332; color: #fff; font-size: 11px; font-weight: 800; line-height: 18px; text-align: center; flex: 0 0 18px; }}
  .paso .t {{ font-size: 13px; font-weight: 800; color: #1b3a32; }}
  .paso .h {{ margin-left: auto; font-size: 10.5px; font-weight: 600; color: #5c6b66; }}
  .fichas {{ width: 100%; border-collapse: collapse; }}
  .tarjeta {{ border-radius: 12px; padding: 8px 12px 7px; min-height: 64px; }}
  .tarjeta .etiq {{ font-size: 10px; letter-spacing: .05em; text-transform: uppercase; font-weight: 700; min-height: 24px; }}
  .tarjeta .num {{ font-size: 22px; font-weight: 800; line-height: 1.05; }}
  .tarjeta .sub {{ font-size: 11px; margin-top: 2px; }}
  .oscura {{ background: #1b4332; color: #fff; }}
  .azul {{ background: #e7f0fa; color: #1d4f91; }}
  .verde {{ background: #e7efe9; color: #1b4332; }}
  .arena {{ background: #f4f7f5; color: #1c2b24; border: 1px solid #e3ebe6; }}
  .menta {{ background: #e7f5ee; color: #1b4332; border: 1px solid #d5e6db; }}
  .naranja {{ background: #f8e8dc; color: #c45c26; }}
  table.datos {{ width: 100%; border-collapse: collapse; border: 1px solid #d5e6db; font-size: 10.5px; }}
  table.datos th {{ padding: 5px 8px; background: #1b4332; color: #fff; font-size: 9.5px; letter-spacing: .04em; text-transform: uppercase; font-weight: 700; }}
  table.datos td {{ padding: 3px 8px; border-bottom: 1px solid #e7efe9; }}
  table.datos.compacta {{ font-size: 10px; }}
  table.datos.compacta th {{ padding: 2px 5px; font-size: 9px; }}
  table.datos.compacta td {{ padding: 1px 5px; }}
  table.datos.compacta th.item, table.datos.compacta td.item {{ width: 28px; text-align: center; font-weight: 700; }}
  table.datos tr.par td {{ background: #f6faf7; }}
  table.datos tr.impar td {{ background: #fff; }}
  table.datos tr.total td {{ background: #e5f3ea; font-weight: 800; border-top: 2px solid #1b4332; border-bottom: none; color: #1b3a32; }}
  .lee {{ width: 100%; border-collapse: separate; border-spacing: 8px 0; margin-top: 6px; }}
  .lee td {{ width: 33.33%; background: #f4faf6; border-left: 3px solid #1f7a4d; border-radius: 8px; padding: 6px 8px; vertical-align: top; font-size: 10.5px; line-height: 1.35; color: #1c2b24; }}
  .lee strong {{ display: block; font-size: 10px; letter-spacing: .04em; text-transform: uppercase; color: #1b4332; margin-bottom: 1px; }}
  .total-esp {{ margin-top: 4px; background: #e7f0fa; border-radius: 8px; padding: 6px 10px; text-align: right; color: #1d4f91; font-weight: 800; font-size: 12px; }}
  .pie {{ display: flex; justify-content: space-between; border-top: 1px solid #e3ebe6; margin-top: 8px; padding-top: 4px; font-size: 9px; color: #6b7a73; }}
</style></head><body>
<table class="marca"><tr>
  <td><img src="{logo}" alt="Colbeef"></td>
  <td class="comite">Comité gerencial y de ventas</td>
</tr></table>
<div class="kicker">Estudio · compensación por ficha técnica</div>
<h2>PORTAFOLIO COMERCIAL - VITRINA COLBEEF</h2>
<p class="bajada">Inventario de cortes de hoy. La ficha de una res queda fija. Menos de 200 kg entra al 10 %. Con 200 kg o más entra al 90 %.</p>
<div class="paso"><span class="n">1</span><span class="t">Separar el inventario de cortes</span><span class="h">Lo que entra en la ficha y lo que no</span></div>
<table class="fichas"><tr>
  <td width="33%" style="padding-right:6px;"><div class="tarjeta oscura"><div class="etiq">Ficha técnica Colbeef</div><div class="num">{kg(estudio["kg_ficha"])} kg</div><div class="sub">Cortes de la lista fija</div></div></td>
  <td width="33%" style="padding:0 6px;"><div class="tarjeta azul"><div class="etiq">Ficha específica</div><div class="num">{kg(estudio["kg_especifica"])} kg</div><div class="sub">{len(especifica)} cortes que no están en la ficha</div></div></td>
  <td width="34%" style="padding-left:6px;"><div class="tarjeta verde"><div class="etiq">Total de cortes</div><div class="num">{kg(estudio["kg_cortes"])} kg</div><div class="sub">Sin alistamiento. Sin coproductos.</div></div></td>
</tr></table>
<div class="paso"><span class="n">2</span><span class="t">Pasar los kilos de la ficha técnica a reses</span><span class="h">{kg(estudio["una_res"])} kg fijos por res completa</span></div>
<table class="fichas"><tr>
  <td width="25%" style="padding-right:6px;"><div class="tarjeta arena"><div class="etiq">Una res, dato fijo</div><div class="num">{kg(estudio["una_res"])} kg</div></div></td>
  <td width="25%" style="padding:0 6px;"><div class="tarjeta oscura"><div class="etiq">Reses teóricas</div><div class="num">{estudio["reses"]}</div><div class="sub">{kg(estudio["kg_ficha"])} ÷ {kg(estudio["una_res"])}</div></div></td>
  <td width="25%" style="padding:0 6px;"><div class="tarjeta menta"><div class="etiq">10 % de Compensación</div><div class="num">{estudio["reses_10"]} reses</div><div class="sub">{kg(estudio["kg_menor"])} kg</div></div></td>
  <td width="25%" style="padding-left:6px;"><div class="tarjeta naranja"><div class="etiq">90 % de Descompensación</div><div class="num">{estudio["reses_90"]} reses</div><div class="sub">{kg(estudio["kg_mayor"])} kg</div></div></td>
</tr></table>
<div class="paso"><span class="n">3</span><span class="t">90 % de Descompensación. Cortes con 200 kg o más</span><span class="h">{len(mayores)} cortes. El % cierra en 100</span></div>
{_tabla_doble(mayores, estudio["kg_mayor"])}
<table class="lee"><tr>
  <td><strong>90 % de Descompensación</strong>Cortes con 200 kg o más. El porcentaje es la parte de cada corte dentro de los {kg(estudio["kg_mayor"])} kg.</td>
  <td><strong>10 % de Compensación</strong>Cortes con menos de 200 kg. Suman {kg(estudio["kg_menor"])} kg y no entran en esta tabla.</td>
  <td><strong>100 %</strong>La suma de los porcentajes de la tabla cierra en 100.</td>
</tr></table>
<div class="paso"><span class="n">4</span><span class="t">Ficha específica, no entra en la división</span><span class="h">{len(especifica)} cortes fuera de la lista fija</span></div>
{_tabla_doble(especifica, estudio["kg_especifica"])}
<div class="total-esp">Total ficha específica {kg(estudio["kg_especifica"])} kg</div>
<footer class="pie"><span>COLBEEF / Portafolio comercial · Compensación</span><span>Elaborado el {fecha_larga(datos["hoy"])} · {hora}</span></footer>
</body></html>"""
