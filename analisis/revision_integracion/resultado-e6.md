# E6 · Tres controles sobre los diseños públicos

23 de diciembre de 2026. [Protocolo](../../datos/revision-integracion/e6/protocolo.md) sellado antes del lote ([huellas](../../datos/revision-integracion/e6/cierre-previo.json)) y escrito cuando ya se conocían los demás resultados. [Resumen](../../datos/revision-integracion/e6/resumen.json) · [Ejecutor](e6_controles.py) · [Análisis](e6_resumir.py)

Plazo de 20 s, seis procesos, Ubuntu 24.04 en WSL2. Todos los fallos son vencimientos.

**a. ABC con la especificación optimizada.** Los ceros de E4 procedían de la especificación.

| Variante | Casos | Selector | Enumeración | ABC en E4 | ABC, especificación optimizada | Selector frente a ABC |
|---|---:|---:|---:|---:|---:|---|
| D | 94 | 76 | 51 | 0 | 46 | 32 a 2, p ≈ 7 × 10⁻⁸; diseños 16/2/2, p ≈ 0,0013 |
| R | 86 | 71 | 46 | 0 | 60 | 16 a 5, p ≈ 0,027; diseños 10/7/3, p ≈ 0,092 |

En R la ventaja del selector no queda establecida entre diseños. ABC y la enumeración no se ordenan igual en las dos variantes.

**b. Nodo alterado en primera posición.** Selector 108, ABC 79 y enumeración 44 de 108 (antes 99, 74 y 41). La regla se cumple: 64 pares discordantes, todos a favor del selector, y 18 de 18 diseños. Los nueve fallos del selector en E3b procedían del tiempo gastado en el primer nodo.

**c. Ordenación sola.**

| | Sin ordenación | Con ordenación |
|---|---:|---:|
| Sin fusión, descarte ni poda | 41 | 98 |
| Con fusión, descarte y poda | 70 | 99 |

La ordenación aporta 29 o 57 defectos según el orden en que se añada, y los demás pasos, 29 o 1. En este panel basta casi por sí sola.

**Límites.** E6a y E6b se comparan con corridas de otra sesión en la misma máquina, salvo selector, enumeración y ABC de E6b entre sí. No hay pasada a 60 s. Se probaron dos posiciones del nodo, la segunda y la primera.
