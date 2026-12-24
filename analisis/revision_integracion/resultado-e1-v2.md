# E1 · Clasificación corregida y comprobación posterior

22 de diciembre de 2026. Sustituye las cifras «sin restauración» de [resultado-e1.md](../sexta_ronda/resultado-e1.md), que se conserva como registro histórico. Hay tres conjuntos de datos separados y ninguno reemplaza a otro.

| Conjunto | Carpeta | Qué contiene |
|---|---|---|
| Campaña original | `datos/sexta-ronda/e1` | 480 registros del 3 de diciembre, sin cambios |
| Campaña, clasificador corregido | `datos/revision-integracion/e1-v2` | Los mismos 480 casos, reglas y tope, repetidos con la prueba de restauración corregida |
| Comprobación posterior | `datos/revision-integracion/testigos-2026-12-22` | Tres reparaciones y una exclusión obtenidas después del lote, con fecha y huella de la red |

## Resultado

Defectos sin restauración mínima / defectos en la brecha.

| Evidencia | S | D | R | D, reparación interna | R, reparación interna |
|---|---:|---:|---:|---:|---:|
| Campaña original (v1) | 4/24 | 14/27 | 18/28 | 12/24 | 12/22 |
| Campaña, clasificador corregido (v2) | 4/24 | 12/27 | 17/28 | 10/24 | 11/22 |
| Con la comprobación posterior | 5/25 | 12/27 | 19/30 | 10/24 | 13/24 |

Con el clasificador corregido la regla previa se cumple contando las salidas primarias, como estaba registrada. Sin ellas, R queda en 22 con la campaña y llega a 24 con los testigos posteriores.

## El error y su alcance

El programa fusiona las señales iguales, salvo complemento, en las entradas donde el nodo tiene un valor exigido. La identidad con una entrada de la puerta sana se define sobre las 65.536 entradas y puede variar dentro de esa clase. La versión 1 miraba solo la primera señal de cada clase. La versión 2 conserva, por clase, un miembro que coincide con una entrada sana y otro que no, si existen.

En los 480 registros cambiaron tres sitios, uno por cada defecto afectado: `filas_8_final_reconexion_04` (D) y `filas_8_reduccion_reconexion_03` (D y R). Todos los demás campos son iguales. Cada decisión se cotejó durante el lote con una búsqueda directa de soportes formados por entradas sanas, que no usa las clases. El tope de 300.000 ramas se alcanzó siempre en cardinalidad tres, de modo que los mínimos de una y dos señales están completos.

## Comprobación posterior

Los tres parches dan el producto en las 65.536 entradas. En cada defecto se excluyeron todos los pares de señales legales en todos los sitios rectificables, así que tres señales es el mínimo. En `wallace_8_final_atasco_05` (D y R) un subconjunto de 29 entradas excluye los soportes de hasta tres señales en `p12`, su único sitio rectificable. El otro tope de D corresponde a un defecto con reparación constante y no altera ningún conteo. Las reparaciones con hasta tres señales pasan a 81, 66 y 66 en S, D y R.

## Reproducción

Desde la raíz. WSL (o Linux) aporta `yosys-abc`. El lote reutiliza los registros que ya existan en `e1-v2/casos`; para repetirlo hay que partir de esa carpeta vacía.

```
.venv/Scripts/python.exe -B -X utf8 analisis/revision_integracion/e1_corregido.py lote
.venv/Scripts/python.exe -B -X utf8 analisis/revision_integracion/e1_v2_resumir.py
.venv/Scripts/python.exe -B -X utf8 analisis/revision_integracion/posteriores.py
.venv/Scripts/python.exe -B -X utf8 analisis/revision_integracion/por_diseno.py
```

El lote de 480 casos tardó 8 min 40 s con doce procesos. `posteriores.py` comprueba además que, al quitar los testigos, se recupera el resumen de la campaña.
