# Sexta ronda · Bloque decisivo · protocolo previo

**Destino acordado.** Ruta B con envío a IEEE Access (decisión del investigador, 3 de diciembre de 2026). Este bloque es el último antes del envío. Su resultado fija la redacción de la tesis. Las observaciones que no señalen un error reproducible o una amenaza a la tesis congelada pasan a limitaciones.

**Tesis que se somete a prueba.** En la reparación de un solo driver de multiplicadores sin signo, una ventana estructural pequeña tomada del netlist defectuoso deja fuera señales que una reparación pequeña necesita. La objeción de la sexta ronda es que, con fallos reversibles, ese resultado se deduce del modelo de fallos. El bloque mide si persiste cuando el netlist defectuoso se optimiza después de la inyección.

## E1 · Fallos seguidos de optimización (ocho bits, exacto)

**Casos.** Los 120 defectos de ocho bits del manifiesto de la campaña principal, sin selección posterior.

**Variantes del netlist defectuoso.**

| Clave | Transformación |
|---|---|
| N | Netlist tal como se inyectó, a nivel de puerta |
| S | ABC `strash` |
| D | ABC `strash; dc2` |
| R | ABC `strash; balance; rewrite; refactor; balance; rewrite; rewrite -z; balance; refactor -z; rewrite -z; balance` (resyn2 escrito en extenso) |

ABC es `yosys-abc` 1.01 de Ubuntu 24.04 bajo WSL2. El netlist se entrega en BLIF y se recupera en AIGER binario. Cada nodo AND y cada salida primaria es un sitio. Un inversor no es sitio ni señal distinta.

**Mediciones, por simulación exhaustiva de los 65.536 pares de operandos.**

1. *Nodo.* Un sitio es rectificable si para cada entrada algún valor forzado produce el producto correcto.
2. *Ventana.* Para cada sitio rectificable, factibilidad booleana y cuadrática sobre las 4, 8 y 16 señales legales más próximas. Regla primaria, por distancia: recorrido en anchura sobre el grafo no dirigido del circuito desde el sitio, con los inversores transparentes y desempate por posición en el netlist. Regla secundaria, por orden: la de la campaña (entradas del sitio y nodos anteriores en orden inverso del netlist). La regla de decisión usa la primaria.
3. *Conjunto ampliado.* Entradas primarias y todos los nodos fuera del cono de salida del sitio. Cardinalidad mínima exacta hasta tres señales y grado mínimo de la función sobre ese soporte. La búsqueda ramifica sobre pares de entradas con valores obligatorios opuestos; tope de 300.000 ramas por sitio. Un tope alcanzado se registra como incompleto y no cuenta como infactible.
4. *Restauración.* Una reparación es de restauración si todas las señales de su soporte coinciden, salvo complemento, con las entradas de la puerta original en la red sana.

**Calibración antes del lote.** (a) Sobre N, con los sitios y ventanas del manifiesto, se deben reproducir las tres columnas `supplied_*` de `oraculo-8b.csv` en los 120 casos. (b) La red sana pasada por S, D y R debe dar el producto en las 65.536 entradas. (c) Cada netlist optimizado debe coincidir con su mutante en las 65.536 entradas. Un fallo de calibración detiene el lote.

**Estimadores por variante, sobre 120.** r: defectos con algún sitio rectificable. W4, W8, W16: defectos con algún sitio rectificable y ventana booleanamente factible. E3: defectos con reparación de hasta tres señales del conjunto ampliado. Brecha: defectos en E3 sin ventana factible de cuatro señales. NR: defectos de la brecha cuya reparación mínima no es de restauración en ningún sitio de cardinalidad mínima.

**Regla de decisión, fijada antes de ejecutar.**

| Resultado en D y en R a la vez | Redacción de la tesis |
|---|---|
| Brecha ≥ 24 de 120 y NR ≥ 30 % de la brecha | *Sostenida.* La pérdida de señal no depende de que la reparación sea la inversa de la mutación. |
| Brecha ≥ 24 de 120 y NR < 30 % | *Acotada.* Hallazgo sobre la heurística de selección de divisores, que persiste tras la resíntesis; se declara que la reparación sigue siendo de restauración. |
| Brecha < 24 en D o en R | *Retirada.* El artículo presenta la descomposición nodo, soporte y grado y el resultado negativo del selector. |

Además, si r < 96 de 120 en D o en R, se informa como resultado propio que la optimización elimina la rectificabilidad de un solo driver. La variante N y S se informan como referencia y no entran en la regla.

## E2 · Techo de rectificabilidad a dieciséis bits

Una consulta por sitio suministrado en los 117 defectos de dieciséis bits y en los 12 defectos públicos: ¿existe una entrada para la que ambos valores forzados difieren de la red sana? Se construye el miter de las dos copias forzadas frente a la red sana y se resuelve con ABC (`fraig` y SAT), 60 s por consulta. UNSAT significa rectificable; SAT se reproduce por simulación; el vencimiento se informa como indeterminado.

## E3 · Diseños públicos con conjunto ampliado y equivalencia relativa

En los 12 defectos de RevSCA, enumeración del piloto sobre el conjunto ampliado, 20 s por brazo. Aceptación de segundo nivel: `cec` de ABC frente a la red sana validada por RevSCA-2.0 y reproducción de cualquier contraejemplo. Se informa aparte de los certificados PAC. Si el tiempo lo permite se añaden diseños del mismo repositorio con la misma regla de extracción; la ampliación se declara antes de ejecutarla.

## Fuera de alcance

Comparación ejecutable con un rectificador algebraico publicado. Se pide el código por escrito y se declara como limitación. La Tabla 4 se sitúa frente a esa literatura con E2.

**Enmienda anterior al lote.** Al probar el script en dos casos se vio que el orden del AIGER de ABC no expresa proximidad estructural. Por eso la ventana primaria se define por distancia y el conjunto ampliado por legalidad (fuera del cono de salida). La enmienda se hizo con dos casos de prueba a la vista (`filas_8_producto_reconexion_01` y `wallace_8_final_atasco_01`) y antes de ejecutar el lote.

La huella de este protocolo y del script se registra en `cierre-previo.json` tras la calibración y antes del lote.

## E3b · Ampliación confirmatoria, declarada antes de ejecutar

**Motivo.** E3 observó 10 de 12 verificados con el selector y 5 de 12 con la enumeración. Esa diferencia era exploratoria. E3b la somete a prueba en un conjunto independiente.

**Conjunto.** Los 18 multiplicadores sin signo de 16 bits del repositorio RevSCA-2.0 (revisión `ca95f1cd`) distintos de los dos de E3: generación BP y SP con las arquitecturas AR-BL, AR-CK, AR-RC, BD-KS, CT-BK, OS-CU, OS-RL, WT-CL y WT-CS. Los 18 fueron admitidos: la convención de pines se identificó y RevSCA verificó cada red sana en 120 s. En cada diseño se extrajeron tres atascos a cero y tres reconexiones con la misma regla y la misma semilla de `defectos_publicos.py`, lo que da 108 defectos. Ningún reparador se ejecutó sobre ellos antes de este registro.

**Procedimiento.** El de E3 sin cambios: `e3_publico.py` con sus tres sitios suministrados, conjunto ampliado, 20 s por brazo, orden de brazos alternado y aceptación por equivalencia SAT frente a la red sana.

**Hipótesis y análisis.** Primaria: el selector verifica más defectos que la enumeración. Prueba exacta de signos bilateral sobre los pares discordantes de los 108 defectos, α = 0,05. Sensibilidad por agrupamiento: prueba de signos sobre los 18 diseños según qué brazo verifica más defectos en cada uno. Se informa además la cobertura de cada brazo con su denominador de 108 y por familia. Los vencimientos cuentan como no verificados. Un error de instrumento se corrige y el par se repite completo. No hay análisis intermedios ni segunda ejecución.

**Interpretación fijada.** Si p < 0,05 a favor del selector en la prueba primaria y la de diseños apunta en la misma dirección, el artículo afirma una ventaja del selector con conjuntos de miles de señales y 20 s, limitada a estos diseños y familias. En otro caso la diferencia de E3 se informa como no confirmada.

## E3c · ABC con el protocolo de E3, declarado antes de ejecutar

**Casos.** Los 108 defectos de E3b (análisis principal) y los 12 de E3 (informados aparte).

**Procedimiento.** `runeco` de Berkeley ABC (`yosys-abc` 1.01) con el lector de parches de `abc_eco.py`. Mismos tres sitios en el mismo orden, mismo conjunto legal de divisores con peso uno, 20 s por defecto contando síntesis y verificación, y la misma aceptación por equivalencia SAT frente a la red sana. Un parche refutado pasa al sitio siguiente.

**Asimetrías que se declaran.** ABC recibe la red sana completa como especificación y no itera por contraejemplos. Los brazos de ASPA reciben un par de operandos fallido y contraejemplos del verificador. El proceso de Julia se calienta fuera del reloj; ABC arranca dentro del reloj. No se limita la memoria.

**Análisis.** Cobertura de ABC sobre 108 y tabla pareada con el selector, con prueba exacta de signos bilateral descriptiva. Se informa el soporte de los parches. Comprobación cruzada: en los 12 defectos de E3, cada respuesta «ECO does not exist» debe corresponder a un sitio no rectificable según E2 y cada parche a un sitio rectificable.

**Prueba previa del instrumento.** Dos casos del panel de E3 (`16bit-BP-DT-LF-stuck-1` y `16bit-SP-DT-LF-rewire-2`). Ninguno de los 108 se ejecutó antes de este registro.

## E3d · Sensibilidad al plazo, 60 s, declarada antes de ejecutar

**Motivo.** El plazo histórico de ABC en este proyecto fue de 60 s. Se comprueba si la ordenación de E3b y E3c depende del plazo de 20 s.

**Procedimiento.** Los mismos 108 defectos, sitios, conjunto legal, aceptación y scripts, con plazo de 60 s para los tres métodos. Se vuelve a ejecutar cada par defecto y método que no quedó verificado a 20 s. Un par verificado a 20 s se cuenta como verificado a 60 s, porque el procedimiento es el mismo con más tiempo. El orden de los métodos dentro de cada defecto se fija por una huella del nombre del caso.

**Análisis.** Cobertura de cada método sobre 108 a 60 s y tablas pareadas selector frente a ABC y selector frente a enumeración, con prueba exacta de signos bilateral. Se informa tal cual, favorezca a quien favorezca. No se probará ningún otro plazo.

## E3e · Ablación del selector, declarada antes de ejecutar

**Motivo.** El selector combina la fusión de señales idénticas, el descarte de constantes, la poda de subconjuntos que no separan los ejemplos y la ordenación por pares distinguidos. La enumeración no tiene ninguno. E3e separa la ordenación de lo demás.

**Brazo nuevo, «poda».** Igual que el selector salvo que las señales conservan el orden del netlist (`selector_ablacion.jl`, una línea de diferencia). Mismos 108 defectos, sitios, conjunto legal y aceptación. Plazo de 20 s; los no verificados se repiten con 60 s, como en E3d.

**Análisis.** Cobertura de «poda» sobre 108 a 20 y 60 s, y tablas pareadas frente al selector y frente a la enumeración con prueba exacta de signos bilateral. Se informa tal cual. Si «poda» iguala al selector, la ventaja se atribuye a la fusión y la poda y no a la ordenación.

## E4 · Diseños públicos optimizados tras la inyección, declarado antes de ejecutar

**Motivo.** En E3 y E3b los fallos se inyectaron sobre netlists sin optimizar, donde restaurar la puerta original es una reparación disponible. E4 repite la medida a dieciséis bits después de optimizar el netlist defectuoso, como E1 hizo a ocho bits.

**Casos.** Los 120 defectos públicos (12 exploratorios y 108 confirmatorios) en dos variantes: D (`strash; dc2`) y R (resyn2 en extenso). Cada netlist optimizado se compara con su mutante en 4.096 vectores.

**Nodo.** Se examinan todos los nodos AND del netlist optimizado. Un nodo se descarta si algún vector falla con ambos valores forzados. Los supervivientes se someten, en orden del netlist y hasta doce por defecto, a la consulta SAT de E2 frente a la red sana original, con 60 s. La exploración se detiene al confirmar tres nodos rectificables. Un defecto sin nodo confirmado se informa como tal, distinguiendo si quedaron consultas indeterminadas o supervivientes sin examinar.

**Búsqueda.** Con los nodos confirmados como sitios suministrados, en orden del netlist, se ejecutan el selector, la enumeración y ABC `runeco` con el conjunto legal, 20 s y la aceptación de E3. El orden de los métodos se fija por una huella del caso. No hay segunda pasada a 60 s.

**Restauración.** Un parche verificado se clasifica como restauración si, en los 4.096 vectores, cada señal de su soporte coincide salvo complemento con una entrada de la puerta original en la red sana. Es una clasificación por muestreo.

**Análisis.** Por variante y sobre 120: defectos con nodo rectificable confirmado, defectos verificados por cada método y clase de los parches. Los resultados se informan tal cual. Las conclusiones sobre diseños públicos se limitarán a lo medido aquí y en E2, E3, E3b.
