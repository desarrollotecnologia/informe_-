# Inventario en cava · Comité Gerencial y de Ventas

Arma cada corte con el inventario vivo de SIRT y lo puede enviar desde `director.controller@colbeef.com`. Quien responda el correo le escribe a ese buzón.

## Qué hace

1. Lee cortes y aprovechamientos en `desposte` solo del propietario Colbeef S.A.S (`EMPRESA_ID` 9999), con todo el inventario de ese propietario. La última caja del producto no tiene fecha de despacho. El congelado entra si fue elaborado en los últimos `DIAS_INVENTARIO` días (450). El refrigerado, solo en los últimos `DIAS_REFRIGERADO` (45), porque una media o un corte refrigerado no permanece meses en cava. El inventario de otros clientes (Olímpica, Más por Menos y demás) no entra.
2. Clasifica el semáforo por días que faltan para vencer: verde desde 15, amarillo entre 8 y 15, naranja entre 0 y 8, rojo por debajo de 0. El lote especial usa solo los lotes de `lotes.txt` y se retira cuando esos lotes ya no tienen saldo.
3. Lee los coproductos del Inventario de Subproductos con la misma fórmula del stock real: ingreso de producción y entrada por ajuste suman; merma y despacho restan.
4. Guarda el PDF en `salida/` y, con `--enviar`, lo adjunta al correo de `destinatarios.txt`. El cuerpo del mensaje solo avisa el total; el informe va en el archivo.

## Puesta en marcha

1. Copiar `.env.example` a `.env` y completar `POSTGRES_PASSWORD` y `SMTP_PASSWORD` del buzón `director.controller@colbeef.com`.
2. Copiar `destinatarios.example.txt` a `destinatarios.txt` y escribir un correo por línea.
3. `generar.bat` arma el PDF y lo abre, sin enviarlo.
4. `enviar.bat` lo arma y lo envía en ese momento.
5. `programar.bat` espera la hora de `HORA_ENVIO` (defecto 07:30, lunes a viernes) y envía. También se puede programar `enviar.bat` en el Programador de tareas de Windows a esa misma hora.

La hora y los días se cambian en `.env` (`HORA_ENVIO`, `DIAS_ENVIO`). El lote de campaña se cambia con `LOTE_ESPECIAL_FECHA`.
