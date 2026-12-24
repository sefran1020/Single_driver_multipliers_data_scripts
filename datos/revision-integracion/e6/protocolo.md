# E6 · Tres controles sobre los diseños públicos, declarados antes de ejecutar

23 de diciembre de 2026. Responden a la [revisión crítica interna](../../../analisis/revision_integracion/respuesta-dictamenes-2026-12-23.md) posterior a los dos dictámenes. Las cifras de E3b, E3c, E3e y E4 ya se conocían al escribir este protocolo. Los resultados se publican salgan como salgan y no sustituyen a los registrados antes.

**Común a los tres.** Código, entorno (Ubuntu 24.04 en WSL2), conjunto legal de señales, plazo de 20 s, seis procesos y aceptación por equivalencia SAT frente a la red sana original, los de E3b, E3c y E4. Los controles se ejecutan uno después de otro. Un vencimiento cuenta como no verificado. No hay segunda pasada a 60 s, análisis intermedios ni segunda ejecución; un error de instrumento se corrige, se anota y el caso se repite completo.

## E6a · ABC con la especificación optimizada

**Motivo.** En E4 ABC recibió la red defectuosa optimizada y la red sana sin optimizar, y no devolvió ningún parche. La red sana sin optimizar no comparte estructura con la defectuosa.

**Casos.** Los 180 pares defecto-variante de E4 con algún nodo confirmado (94 en D y 86 en R), con los mismos nodos en el mismo orden.

**Cambio único.** La especificación que lee `runeco` es la red sana optimizada con el mismo guion que la defectuosa (D o R). La optimización queda fuera del reloj y su equivalencia con la red sana se comprueba por SAT. El verificador de aceptación sigue usando la red sana original, como para el selector.

**Análisis.** Verificados por ABC en cada variante y tabla pareada con el selector de E4, con prueba exacta de signos bilateral descriptiva. Si ABC verifica alguno, el artículo dirá que los ceros de E4 procedían de esa configuración y dará las dos.

## E6b · Nodo alterado en primera posición

**Motivo.** En los 108 defectos confirmatorios el nodo alterado es siempre el segundo de los tres suministrados, y parte de los fallos no llega a proponer nada en él.

**Casos y cambio único.** Los 108 de E3b. Los tres nodos son los mismos y el alterado pasa al primer lugar; los otros dos conservan su orden. Métodos: selector, enumeración y ABC `runeco`. El orden de los métodos en cada defecto se fija por una huella del nombre del caso.

**Análisis.** Principal: prueba exacta de signos bilateral, selector frente a enumeración, sobre los pares discordantes (α = 0,05), y la misma prueba por diseño. Si ambas favorecen al selector, se dirá que la ventaja se mantiene con el nodo alterado en primer lugar; si no, que depende de la posición. Selector frente a ABC y la comparación con la posición original, medida en otra sesión, son descriptivas.

## E6c · Ordenación sin fusión, descarte ni poda

**Motivo.** E3e añadió los componentes en un solo orden. Falta el cuarto brazo.

**Casos y cambio único.** Los 108 de E3b con los nodos en su orden original. Brazo nuevo, «ordenacion»: enumera los soportes como la enumeración, con las señales ordenadas por la misma puntuación del selector. No fusiona señales iguales, no descarta constantes y no poda subconjuntos (`selector_orden.jl`).

**Análisis.** Cobertura sobre 108 y tabla de dos factores con la enumeración (41), la poda (70) y el selector (99). Se dan los incrementos en los dos órdenes posibles y tablas pareadas frente a los otros brazos. Todo es descriptivo.

## Prueba previa del instrumento

Solo con defectos del panel exploratorio, que no forma parte de los 108: `16bit-BP-DT-LF-stuck-1` y `16bit-SP-DT-LF-rewire-2`. En E6a esos dos defectos están entre los casos; sus registros se conservan. La huella de este protocolo y de los programas se guarda en `cierre-previo.json` después de la prueba y antes del lote.
