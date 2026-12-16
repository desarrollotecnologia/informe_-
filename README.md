# Inventario en cava · Comité Gerencial y de Ventas

Arma cada día tres PDF del portafolio comercial y los envía desde `no-responder-sirt@colbeef.com.co`.

## Qué hace

1. Lee cortes y aprovechamientos en `desposte` solo del propietario Colbeef S.A.S (`EMPRESA_ID` 9999), con todo el inventario de ese propietario. La última caja del producto no tiene fecha de despacho. El congelado entra si fue elaborado en los últimos `DIAS_INVENTARIO` días (450). El refrigerado, solo en los últimos `DIAS_REFRIGERADO` (45), porque una media o un corte refrigerado no permanece meses en cava. El inventario de otros clientes (Olímpica, Más por Menos y demás) no entra.
2. Clasifica el semáforo por días que faltan para vencer: verde desde 15, amarillo entre 8 y 15, naranja entre 0 y 8, rojo por debajo de 0. El lote especial usa solo los lotes de `lotes.txt` y se retira cuando esos lotes ya no tienen saldo.
3. Lee los coproductos del Inventario de Subproductos con la misma fórmula del stock real: ingreso de producción y entrada por ajuste suman; merma y despacho restan.
4. Guarda en `salida/` estos tres PDF y, con `--enviar`, los adjunta en un solo correo a `destinatarios.txt`:
   - `portafolio comercial - vitrina colbeef.pdf`
   - `resumen portafolio comercial - vitrina colbeef.pdf`
   - `compensacion - vitrina colbeef.pdf`

## Puesta en marcha en el servidor

1. Clonar el repositorio. El `.env` no va en git: copiarlo al servidor y completar las claves. La hora queda en `HORA_ENVIO=06:00` y `DIAS_ENVIO=1,2,3,4,5,6,7`.
2. `pip install -r requirements.txt`. Hace falta Python, y Chrome o Edge para armar los PDF.
3. `generar.bat` arma los tres PDF y abre el general, sin enviarlo.
4. `enviar.bat` los arma y los envía en ese momento.
5. En el servidor, ejecutar una vez `instalar-tareas.bat` con el usuario que queda iniciado. Crea la tarea de las 6:00 y otra al encender: si ese día no se envió, lo envía solo. `al-iniciar.bat` y `diario.bat` hacen esa revisión.

La hora y los días se cambian en `.env`. Los lotes de la campaña se cambian en `lotes.txt`. La ficha de una res está en `ficha_tecnica_colbeef.txt`.
