"""Tablero local del inventario. Cada recarga vuelve a leer SIRT y los coproductos."""

from __future__ import annotations

import importlib
import json
import threading
import webbrowser
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PUERTO = 8765


def _leer() -> dict:
    import app.config as config
    import app.inventario as inventario

    importlib.reload(config)
    importlib.reload(inventario)
    cfg = config.cargar()
    if not cfg.pg_password:
        raise RuntimeError("Falta POSTGRES_PASSWORD en .env")
    resumen = inventario.construir(cfg)
    lineas = inventario.detalle(cfg, resumen["hoy"])
    coproductos = [
        {"producto": item["producto"], "kg": item["kg"]}
        for item in resumen["coproductos"]
        if item["kg"] > 0
    ]
    return {
        "generado": resumen["generado"].strftime("%d/%m/%Y %H:%M"),
        "hoy": resumen["hoy"].isoformat(),
        "lotes": list(resumen["lotes"]),
        "kg_cortes": resumen["kg_cortes"],
        "kg_aprovechamientos": resumen["kg_aprovechamientos"],
        "kg_coproductos": resumen["kg_coproductos"],
        "kg_total": resumen["kg_total"],
        "aviso": resumen["aviso_coproductos"],
        "lineas": lineas,
        "coproductos": coproductos,
    }


def _pagina(datos: dict) -> str:
    payload = json.dumps(datos, ensure_ascii=False).replace("<", "\\u003c")
    return r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Inventario en cava · Colbeef</title>
<style>
  :root {
    --fondo: #f4f6f4;
    --tinta: #1c2b24;
    --suave: #5c6b63;
    --linea: #d7e0da;
    --verde: #1b4332;
    --verde-suave: #e7efe9;
    --buena: #1f7a4d;
    --top: #c45c26;
    --vencido: #b42318;
    --papel: #ffffff;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: var(--fondo);
    color: var(--tinta);
    font: 14px/1.4 "Segoe UI", Calibri, sans-serif;
  }
  header {
    background: var(--verde);
    color: #fff;
    padding: 16px 22px 14px;
    display: flex;
    justify-content: space-between;
    gap: 16px;
    align-items: flex-end;
  }
  header h1 { margin: 0; font-size: 20px; font-weight: 650; letter-spacing: 0.01em; }
  header p { margin: 2px 0 0; color: #d5e6db; font-size: 12px; }
  header button {
    background: #fff;
    color: var(--verde);
    border: 0;
    border-radius: 4px;
    padding: 8px 12px;
    font: inherit;
    font-weight: 650;
    cursor: pointer;
  }
  .ajustes {
    padding: 12px 22px 0;
    color: var(--suave);
    font-size: 12px;
  }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
  .chip {
    background: var(--papel);
    border: 1px solid var(--linea);
    border-radius: 99px;
    padding: 3px 8px;
    color: var(--tinta);
  }
  .filtros {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding: 12px 22px;
  }
  .filtros label { display: flex; flex-direction: column; gap: 4px; font-size: 11px; color: var(--suave); }
  .filtros select, .filtros input {
    background: var(--papel);
    color: var(--tinta);
    border: 1px solid var(--linea);
    border-radius: 4px;
    padding: 7px 8px;
    font: inherit;
    min-width: 160px;
  }
  .layout {
    display: grid;
    grid-template-columns: minmax(0, 1.45fr) minmax(300px, 0.85fr);
    gap: 14px;
    padding: 0 22px 28px;
    align-items: start;
  }
  .panel {
    background: var(--papel);
    border: 1px solid var(--linea);
    border-radius: 6px;
  }
  .panel h2 {
    margin: 0;
    padding: 10px 12px;
    background: var(--verde-suave);
    color: var(--verde);
    font-size: 13px;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }
  table { width: 100%; border-collapse: collapse; }
  th, td { padding: 7px 10px; text-align: left; border-bottom: 1px solid #eef3ef; }
  th { font-size: 11px; color: var(--suave); font-weight: 650; position: sticky; top: 0; background: #fbfcfb; }
  td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
  tr.vencido td { background: #fdecee; }
  tr.top15 td { background: #f8f1d4; }
  tr.vencido td.dias { color: var(--vencido); font-weight: 700; }
  tr.top15 td.dias { color: #8a6a12; font-weight: 700; }
  tfoot td { font-weight: 700; background: #e5f3ea; }
  .tabla-wrap { max-height: 68vh; overflow: auto; }
  .lado { display: flex; flex-direction: column; gap: 14px; }
  .kpis { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; padding: 12px; }
  .kpi { border: 1px solid var(--linea); border-radius: 6px; padding: 8px 10px; }
  .kpi span { display: block; color: var(--suave); font-size: 11px; text-transform: uppercase; letter-spacing: 0.03em; }
  .kpi strong { display: block; font-size: 22px; font-variant-numeric: tabular-nums; }
  .kpi em { display: block; font-style: normal; color: var(--suave); font-size: 12px; }
  .donut-fila { display: flex; gap: 12px; align-items: center; padding: 12px; }
  .leyenda { list-style: none; margin: 0; padding: 0; font-size: 13px; }
  .leyenda li { display: flex; justify-content: space-between; gap: 12px; padding: 3px 0; }
  .punto { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; }
  .nota { margin: 0; padding: 0 12px 12px; color: var(--suave); font-size: 12px; }
  .aviso { margin: 12px 22px 0; padding: 10px 12px; background: #f8f1d4; border-radius: 6px; }
  @media (max-width: 980px) {
    .layout { grid-template-columns: 1fr; }
    .tabla-wrap { max-height: none; }
  }
</style>
</head>
<body>
<header>
  <div>
    <h1>Inventario en cava · Colbeef</h1>
    <p id="subtitulo"></p>
  </div>
  <button type="button" onclick="location.reload()">Actualizar</button>
</header>
<p class="ajustes" id="ajustes"></p>
<div class="chips" id="chips" style="padding: 0 22px;"></div>
<div class="filtros">
  <label>Lote<select id="f-lote"><option value="">Todos los lotes del informe</option></select></label>
  <label>Categoría<select id="f-cat"><option value="">Cortes y aprovechamientos</option></select></label>
  <label>Conservación<select id="f-cons"><option value="">Congelado y refrigerado</option></select></label>
  <label>Vencimiento<select id="f-estado">
    <option value="">Todos los estados</option>
    <option value="buena">Buena fecha</option>
    <option value="top15">Top 15 días</option>
    <option value="vencido">Vencido</option>
    <option value="sin fecha">Sin fecha</option>
  </select></label>
  <label>Producto<input id="f-texto" type="search" placeholder="Buscar corte"></label>
</div>
<p class="aviso" id="aviso" hidden></p>
<div class="layout">
  <section class="panel">
    <h2>Producto en inventario</h2>
    <div class="tabla-wrap">
      <table>
        <thead>
          <tr>
            <th>Producto</th><th>Lote</th><th>Conservación</th>
            <th class="num">Und</th><th class="num">Días</th><th class="num">Kg</th>
          </tr>
        </thead>
        <tbody id="cuerpo"></tbody>
        <tfoot>
          <tr><td colspan="3">Total de la vista</td><td class="num" id="t-und"></td><td></td><td class="num" id="t-kg"></td></tr>
        </tfoot>
      </table>
    </div>
  </section>
  <aside class="lado">
    <section class="panel" id="panel-lote">
      <h2>Lote especial</h2>
      <p class="nota" id="lote-nota"></p>
      <div class="chips" id="lote-chips"></div>
      <table>
        <thead><tr><th>Producto</th><th>Lote</th><th class="num">Und</th><th class="num">Días</th><th class="num">Kg</th></tr></thead>
        <tbody id="lote-cuerpo"></tbody>
      </table>
    </section>
    <section class="panel">
      <h2>Vista actual</h2>
      <div class="kpis">
        <div class="kpi"><span>Kilos</span><strong id="k-kg"></strong></div>
        <div class="kpi"><span>Unidades</span><strong id="k-und"></strong></div>
        <div class="kpi"><span>% vencido</span><strong id="k-ven"></strong><em id="k-ven-kg"></em></div>
        <div class="kpi"><span>Informe completo</span><strong id="k-inf"></strong><em>lotes + coproductos</em></div>
      </div>
      <div class="donut-fila">
        <svg id="donut" viewBox="0 0 42 42" width="148" height="148" aria-label="Participación por vencimiento"></svg>
        <ul class="leyenda" id="leyenda"></ul>
      </div>
      <p class="nota">Buena fecha: más de 15 días. Top 15 días: de 0 a 15. Vencido: fecha ya pasada. El donut sigue el filtro de esta pantalla.</p>
    </section>
    <section class="panel">
      <h2>Kilos por categoría</h2>
      <table>
        <thead><tr><th>Categoría</th><th>Conservación</th><th class="num">Kg</th></tr></thead>
        <tbody id="cats"></tbody>
      </table>
    </section>
    <section class="panel">
      <h2>Participación por producto</h2>
      <table>
        <thead><tr><th>Producto</th><th class="num">Kg</th><th class="num">%</th></tr></thead>
        <tbody id="part"></tbody>
      </table>
    </section>
    <section class="panel" id="panel-copro">
      <h2>Coproductos</h2>
      <table>
        <thead><tr><th>Producto</th><th class="num">Kg</th></tr></thead>
        <tbody id="copro"></tbody>
      </table>
      <p class="nota">Saldo del Inventario de Subproductos. El ingreso suma y la salida resta. No dependen del lote de desposte.</p>
    </section>
  </aside>
</div>
<script>
const DATOS = __PAYLOAD__;

const fmt = new Intl.NumberFormat("es-CO", { maximumFractionDigits: 0 });
const fmt1 = new Intl.NumberFormat("es-CO", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const pct = new Intl.NumberFormat("es-CO", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function kg(n) { return fmt.format(Math.round(n)); }
function unico(valores) {
  return [...new Set(valores)].sort((a, b) => a.localeCompare(b, "es"));
}
function llenar(select, valores) {
  for (const valor of valores) {
    const op = document.createElement("option");
    op.value = valor;
    op.textContent = valor;
    select.appendChild(op);
  }
}

document.getElementById("subtitulo").textContent =
  "Lectura del " + DATOS.generado + " · propietario COLBEEF S.A.S · inventario completo";
document.getElementById("ajustes").textContent =
  "El tablero trae todo el inventario de Colbeef. El lote especial usa solo los lotes señalados y se retira cuando ya no tengan saldo. Recarga después de cada cambio.";
document.getElementById("chips").innerHTML = "";
document.getElementById("k-inf").textContent = kg(DATOS.kg_total);
if (DATOS.aviso) {
  const aviso = document.getElementById("aviso");
  aviso.hidden = false;
  aviso.textContent = DATOS.aviso;
}

llenar(document.getElementById("f-lote"), unico(DATOS.lineas.map((f) => f.lote)));
llenar(document.getElementById("f-cat"), unico(DATOS.lineas.map((f) => f.categoria)));
llenar(document.getElementById("f-cons"), unico(DATOS.lineas.map((f) => f.conservacion)));

function visibles() {
  const lote = document.getElementById("f-lote").value;
  const cat = document.getElementById("f-cat").value;
  const cons = document.getElementById("f-cons").value;
  const estado = document.getElementById("f-estado").value;
  const texto = document.getElementById("f-texto").value.trim().toLowerCase();
  return DATOS.lineas.filter((f) => {
    if (lote && f.lote !== lote) return false;
    if (cat && f.categoria !== cat) return false;
    if (cons && f.conservacion !== cons) return false;
    if (estado && f.estado !== estado) return false;
    if (texto && !f.producto.toLowerCase().includes(texto)) return false;
    return true;
  });
}

function sumar(filas, campo) {
  return filas.reduce((total, fila) => total + fila[campo], 0);
}

function pintarLote() {
  const filas = DATOS.lineas.filter((f) => f.indicador);
  const panel = document.getElementById("panel-lote");
  const kgLote = sumar(filas, "kg");
  if (kgLote <= 0) {
    panel.hidden = true;
    return;
  }
  const codigos = unico(filas.map((f) => f.lote));
  document.getElementById("lote-nota").textContent =
    kg(kgLote) + " kg de los lotes señalados que siguen en cava. El resto de esta pantalla es todo Colbeef.";
  document.getElementById("lote-chips").innerHTML = codigos.map((lote) => '<span class="chip">' + lote + "</span>").join("");
  document.getElementById("lote-cuerpo").innerHTML = filas.map((f) => {
    const dias = f.dias === null ? "—" : fmt.format(f.dias);
    return "<tr class=\"" + f.estado + "\"><td>" + f.producto + "</td><td>" + f.lote +
      "</td><td class=\"num\">" + fmt.format(f.und) + "</td><td class=\"num dias\">" + dias +
      "</td><td class=\"num\">" + fmt1.format(f.kg) + "</td></tr>";
  }).join("") + "<tr><td colspan=\"4\"><strong>Total del indicador</strong></td><td class=\"num\"><strong>" +
    fmt1.format(kgLote) + "</strong></td></tr>";
}

function pintar() {
  const filas = visibles();
  const totalKg = sumar(filas, "kg");
  const totalUnd = sumar(filas, "und");
  const bandas = { buena: 0, top15: 0, vencido: 0, "sin fecha": 0 };
  for (const fila of filas) bandas[fila.estado] = (bandas[fila.estado] || 0) + fila.kg;

  const cuerpo = document.getElementById("cuerpo");
  cuerpo.innerHTML = filas.map((f) => {
    const dias = f.dias === null ? "—" : fmt.format(f.dias);
    return "<tr class=\"" + f.estado + "\"><td>" + f.producto + "</td><td>" + f.lote +
      "</td><td>" + f.conservacion + "</td><td class=\"num\">" + fmt.format(f.und) +
      "</td><td class=\"num dias\">" + dias + "</td><td class=\"num\">" + fmt1.format(f.kg) + "</td></tr>";
  }).join("");
  document.getElementById("t-und").textContent = fmt.format(totalUnd);
  document.getElementById("t-kg").textContent = fmt1.format(totalKg);
  document.getElementById("k-kg").textContent = kg(totalKg);
  document.getElementById("k-und").textContent = fmt.format(totalUnd);
  const ven = bandas.vencido || 0;
  document.getElementById("k-ven").textContent = (totalKg ? pct.format(ven / totalKg * 100) : "0,00") + " %";
  document.getElementById("k-ven-kg").textContent = kg(ven) + " kg";

  const partes = [
    ["Buena fecha", bandas.buena || 0, "#1f7a4d"],
    ["Top 15 días", bandas.top15 || 0, "#c45c26"],
    ["Vencido", bandas.vencido || 0, "#b42318"],
  ];
  if (bandas["sin fecha"]) partes.push(["Sin fecha", bandas["sin fecha"], "#5c6b63"]);
  const base = partes.reduce((t, p) => t + p[1], 0) || 1;
  let offset = 25;
  const circulos = partes.map((p) => {
    const largo = p[1] / base * 100;
    const nodo = '<circle cx="21" cy="21" r="15.9" fill="none" stroke="' + p[2] +
      '" stroke-width="5" pathLength="100" stroke-dasharray="' + largo.toFixed(2) +
      " " + (100 - largo).toFixed(2) + '" stroke-dashoffset="' + offset.toFixed(2) + '"></circle>';
    offset -= largo;
    return nodo;
  }).join("");
  document.getElementById("donut").innerHTML =
    '<circle cx="21" cy="21" r="15.9" fill="none" stroke="#e7efe9" stroke-width="5"></circle>' + circulos;
  document.getElementById("leyenda").innerHTML = partes.map((p) =>
    "<li><span><i class=\"punto\" style=\"background:" + p[2] + "\"></i>" + p[0] +
    "</span><span>" + kg(p[1]) + " kg · " + pct.format(p[1] / base * 100) + " %</span></li>"
  ).join("");

  const cats = new Map();
  for (const fila of filas) {
    const clave = fila.categoria + "|" + fila.conservacion;
    cats.set(clave, (cats.get(clave) || 0) + fila.kg);
  }
  document.getElementById("cats").innerHTML = [...cats.entries()]
    .sort((a, b) => b[1] - a[1])
    .map(([clave, valor]) => {
      const [cat, cons] = clave.split("|");
      return "<tr><td>" + cat + "</td><td>" + cons + "</td><td class=\"num\">" + fmt1.format(valor) + "</td></tr>";
    }).join("") + "<tr><td colspan=\"2\"><strong>Total de la vista</strong></td><td class=\"num\"><strong>" + fmt1.format(totalKg) + "</strong></td></tr>";

  const productos = new Map();
  for (const fila of filas) productos.set(fila.producto, (productos.get(fila.producto) || 0) + fila.kg);
  const orden = [...productos.entries()].sort((a, b) => b[1] - a[1]);
  const cabeza = orden.slice(0, 8);
  const resto = orden.slice(8).reduce((t, par) => t + par[1], 0);
  let htmlPart = cabeza.map(([nombre, valor]) =>
    "<tr><td>" + nombre + "</td><td class=\"num\">" + kg(valor) + "</td><td class=\"num\">" +
    pct.format(totalKg ? valor / totalKg * 100 : 0) + " %</td></tr>"
  ).join("");
  if (resto > 0) {
    htmlPart += "<tr><td>Otros productos</td><td class=\"num\">" + kg(resto) + "</td><td class=\"num\">" +
      pct.format(totalKg ? resto / totalKg * 100 : 0) + " %</td></tr>";
  }
  document.getElementById("part").innerHTML = htmlPart;

  const copro = DATOS.coproductos;
  const kgCopro = copro.reduce((t, item) => t + item.kg, 0);
  document.getElementById("copro").innerHTML = copro.map((item) =>
    "<tr><td>" + item.producto + "</td><td class=\"num\">" + fmt1.format(item.kg) + "</td></tr>"
  ).join("") + "<tr><td><strong>Total</strong></td><td class=\"num\"><strong>" + fmt1.format(kgCopro) + "</strong></td></tr>";
  document.getElementById("panel-copro").hidden = copro.length === 0 && !DATOS.aviso;
}

for (const id of ["f-lote", "f-cat", "f-cons", "f-estado", "f-texto"]) {
  document.getElementById(id).addEventListener("input", pintar);
}
pintarLote();
pintar();
</script>
</body>
</html>
""".replace("__PAYLOAD__", payload)


class _Manejador(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?", 1)[0] not in ("/", "/index.html"):
            self.send_error(404)
            return
        try:
            print("Leyendo inventario...")
            cuerpo = _pagina(_leer()).encode("utf-8")
        except Exception as exc:
            cuerpo = f"<pre>{exc}</pre>".encode("utf-8")
            self.send_response(500)
        else:
            self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, formato, *args):
        print(formato % args)


def main() -> None:
    servidor = ThreadingHTTPServer((HOST, PUERTO), _Manejador)
    url = f"http://{HOST}:{PUERTO}"
    print(f"Tablero en {url}")
    print("Cada recarga vuelve a leer SIRT. Cierre esta ventana para detenerlo.")
    threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("Tablero detenido.")


if __name__ == "__main__":
    main()
