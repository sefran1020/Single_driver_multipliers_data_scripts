# E5 · Selector y enumeración en la brecha de ocho bits

22 de diciembre de 2026. [Protocolo](../../datos/revision-integracion/e5/protocolo.md) sellado antes de las corridas ([huellas](../../datos/revision-integracion/e5/cierre-previo.json)). [Datos por caso](../../datos/revision-integracion/e5/resumen-por-caso.csv) · [Programa](e5_brecha.py) · [Resumen](e5_resumir.py)

**Decisión según la regla previa: no se afirma una ventaja del selector en la brecha.** A 20 s los pares discordantes son 2 en D y 4 en R, todos a favor del selector, con p = 0,50 y p = 0,125. La cobertura del selector es 25/27 (93 %) y 26/30 (87 %); al no llegar a 90 % en R, las fracciones se informan sin calificativo.

| Soporte mínimo | Variante | Casos | Selector 20 / 60 s | Sin ordenación 20 / 60 s | Enumeración 20 / 60 s |
|---|---|---:|---:|---:|---:|
| Una o dos señales | D | 23 | 23 / 23 | 23 / 23 | 23 / 23 |
| Una o dos señales | R | 22 | 22 / 22 | 22 / 22 | 22 / 22 |
| Tres señales | D | 4 | 2 / 4 | 0 / 1 | 0 / 0 |
| Tres señales | R | 8 | 4 / 7 | 0 / 1 | 0 / 0 |

- **La ventana era el límite en la mayor parte de la brecha.** Con todas las señales legales, cualquiera de los tres métodos recupera los 45 casos de una o dos señales.
- **Con tres señales vuelve a limitar la búsqueda.** Es una lectura descriptiva de doce casos que comparten defectos entre D y R. A 60 s, en R, la diferencia frente a la enumeración es 7 a 0 (p = 0,016); no era el análisis principal.
- **Todos los parches hallados tienen el tamaño mínimo** que daba el análisis exacto.
- **Regla de acceso.** Si solo se leen señales anteriores al nodo, como en los diseños públicos, sigue habiendo reparación en 25 de 27 y 26 de 30, no la hay en 2 y 2, y 2 casos de R quedan indeterminados.

**Límites.** Ocho bits, entre 190 y 440 señales por nodo, un nodo suministrado por caso y casos elegidos por tener reparación pequeña conocida. ABC no se ejecutó. Los tiempos de los casos cercanos al plazo pueden variar: `filas_8_reduccion_sustitucion_01` (R) venció a 20 s y al repetirlo terminó en 18,0 s; cuenta como no verificado a 20 s.

**Ejecución.** Con `.venv` y Julia 1.12.4 de Windows, seis procesos. El programa busca Julia en el PATH o en la variable `JULIA`.
