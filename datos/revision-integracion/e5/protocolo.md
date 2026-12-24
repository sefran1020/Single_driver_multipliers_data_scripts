# E5 · Selector y enumeración en la brecha de ocho bits · protocolo previo

Escrito el 22 de diciembre de 2026, antes de ejecutar ningún reparador sobre estos casos. Destino del artículo: *Integration* (decisión del investigador).

**Pregunta.** En los defectos de la brecha existe una reparación de hasta tres señales que la ventana de cuatro señales cercanas no contiene. Cuando se ofrecen a la búsqueda todas las señales legales, ¿la encuentra dentro del plazo? El tamaño mínimo se conoce de antemano por el análisis exacto, de modo que un fallo solo puede deberse a la búsqueda.

**Lo que ya se conocía.** Los casos, sus nodos y sus soportes mínimos (E1 v2 y comprobación posterior). El resultado público de E3b a E4, favorable al selector. No se había ejecutado ningún brazo sobre las redes optimizadas de ocho bits.

**Casos.** Todos los defectos de la brecha en D y en R, sin selección: 27 en D y 30 en R. De los 30 de R, 28 proceden del lote registrado y 2 de la comprobación posterior; se informan también por separado. D y R parten de la misma muestra, así que se analizan por variante y no se suman como independientes.

**Nodo suministrado.** Uno por caso: el primero, en el orden del netlist, entre los que alcanzan el soporte mínimo del defecto. Las salidas primarias van al final del netlist y solo se usan si ningún nodo interno alcanza ese mínimo. La localización queda fuera de la pregunta.

**Señales admisibles, iguales a las del análisis exacto.** Entradas primarias y todo nodo AND fuera del cono de salida del nodo, sin inversores ni salidas. Para que la búsqueda pueda leer señales que en el archivo aparecen después del nodo, el netlist se reordena: primero las puertas ajenas al cono, en su orden original, después el nodo y por último su cono. Se comprueba que la red reordenada calcula las mismas salidas en las 65.536 entradas.

**Clase de funciones.** Hasta tres señales y grado dos en todos los brazos. Según E1, cada caso tiene una reparación dentro de esa clase.

**Brazos.** Selector (`selector.jl`), poda sin ordenación (`selector_ablacion.jl`, política `poda`) y enumeración. Son los programas de E3b y E3e, sin cambios. ABC no interviene: con las opciones usadas no devolvió parches en redes optimizadas (E4).

**Verificador, igual para todos.** Evaluación de las 65.536 entradas. El contraejemplo es la primera entrada errónea en una permutación fijada por una semilla del caso, igual para los tres brazos. El ejemplo inicial es la primera entrada errónea del netlist defectuoso en esa permutación.

**Presupuesto.** 20 s por caso y brazo, con síntesis y verificación. Los no verificados se repiten desde el principio con 60 s. No se probará otro plazo. El reloj empieza al abrir el caso; quedan fuera la preparación de archivos, el arranque de Julia y su calentamiento con un caso ajeno al análisis. Seis procesos simultáneos. El orden de los brazos se fija por una huella del caso. Sin límite de memoria.

**Análisis principal.** Defectos verificados a 20 s por selector y enumeración, sobre 27 y sobre 30. Prueba exacta de signos bilateral sobre pares discordantes en cada variante. Se afirma una ventaja del selector en la brecha solo si p < 0,05 a su favor en D y en R a la vez.

**Lectura fijada de la cobertura del selector a 20 s.**

| Resultado | Redacción |
|---|---|
| Al menos 90 % en D y en R | Ofrecidas todas las señales legales, la búsqueda recupera casi toda la brecha: el límite era la ventana |
| Menos de 50 % en D o en R | Al ampliar las señales, el límite pasa en buena parte a la búsqueda |
| Otro | Se informan las fracciones sin calificativo |

**Secundarios, descriptivos.** Cobertura a 60 s y del brazo de poda; cobertura por tamaño mínimo (una, dos o tres señales); número de propuestas; tamaño del soporte hallado frente al mínimo; si el parche es de restauración, sobre las 65.536 entradas; si usa alguna señal posterior al nodo en el netlist original.

**Regla de acceso de E3b a E4.** Aquellas búsquedas solo leían señales anteriores al nodo. Con el análisis exacto de E1 y su tope de 300.000 ramas se calcula, en los nodos de soporte mínimo de cada caso, si queda alguna reparación de hasta tres señales anteriores. No ejecuta ningún brazo.

**Prueba del instrumento.** Dos defectos de la brecha de S que no pertenecen a la de D ni a la de R. No entran en el análisis.

**Errores.** Una búsqueda que termine agotada contradice E1: detiene el lote y se investiga. Un error de instrumento se corrige y se repiten los tres brazos del caso. Los vencimientos cuentan como no verificados.

**Alcance.** Ocho bits, dos arquitecturas propias, centenares de señales por nodo y casos elegidos por tener una reparación pequeña conocida. La cobertura no se extrapola a defectos sin esa condición.
