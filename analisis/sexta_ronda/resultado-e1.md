# Sexta ronda · E1 · Fallos seguidos de optimización

**Decisión según la regla previa: tesis sostenida, con un resultado de nodo que pasa a primer plano.** En las dos variantes optimizadas la brecha supera el umbral de 24 de 120 y más del 30 % de la brecha carece de reparación de restauración. Además, la optimización deja sin ningún sitio rectificable a 52 y 53 de los 120 defectos. [Protocolo](../../datos/sexta-ronda/protocolo.md) · [Huellas previas](../../datos/sexta-ronda/cierre-previo.json) · [Resumen por caso](../../datos/sexta-ronda/e1/resumen-por-caso.csv) · [Script](e1_optimizado.py)

| Variante | Con sitio rectificable | Ventana factible, 4 / 8 / 16 señales | Hasta 3 señales del conjunto ampliado | Brecha | Brecha sin restauración |
|---|---:|---:|---:|---:|---:|
| N, tal como se inyectó | 120 | 67 / 74 / 79 | 120 | 53 | 0 |
| S, `strash` | 81 | 56 / 60 / 62 | 80 | 24 | 4 |
| D, `strash; dc2` | 68 | 39 / 48 / 51 | 66 | 27 | 14 |
| R, resyn2 | 67 | 36 / 48 / 50 | 64 | 28 | 18 |

Denominador: los 120 defectos de ocho bits. Todas las cifras proceden de simulación exhaustiva de los 65.536 pares de operandos. La ventana es la de distancia estructural. La brecha cuenta los defectos reparables con hasta tres señales legales que no tienen ventana factible de cuatro señales en ningún sitio rectificable.

## Lectura

- **La objeción de la sexta ronda se confirma sobre N.** En el netlist sin optimizar, las 53 reparaciones de la brecha admiten restauración de la puerta original. Ese resultado, tomado solo, se deduce del modelo de fallos.
- **Tras optimizar, la brecha persiste y deja de ser restauración.** En D, 14 de 27 defectos de la brecha no tienen ningún soporte mínimo formado por las entradas de la puerta original. En R son 18 de 28. Proceden de reconexiones (8 y 9) y de sustituciones (5 y 8).
- **El nodo limita antes que la señal.** De los 30 atascos solo 2 conservan un sitio rectificable tras `dc2` o resyn2: la propagación de constantes reparte el defecto entre varios nodos. Las inversiones conservan 23 y 22 de 30, siempre con ventana factible.
- **Soporte y grado.** Cuando existe reparación de hasta tres señales, casi siempre bastan dos (57 de 66 en D; 51 de 64 en R) y el grado es uno o dos en todos los casos.

## Límites

- Ocho bits, cuatro familias de mutación y dos arquitecturas propias. El umbral de 24 se fijó antes del lote y las brechas observadas (27 y 28) lo superan por poco.
- La regla de ventana por distancia y la legalidad por cono se enmendaron tras ver dos casos de prueba y antes del lote. Con la regla secundaria por orden, la ventana de cuatro señales es factible en 38 (D) y 37 (R) defectos.
- El campo `ninguna_restauracion` se añadió tras una primera pasada. Los demás campos de los 480 registros coincidieron entre ambas pasadas.
- En 2 (D) y 3 (R) defectos la búsqueda de soporte alcanzó el tope de ramas en algún sitio. Esos sitios no cuentan como reparables, de modo que E3 es una cota inferior.
- La reparación exacta aquí medida es existencia sobre el producto completo. No interviene ningún reparador ni verificador externo.
