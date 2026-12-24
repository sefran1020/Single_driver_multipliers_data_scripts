# Sexta ronda · Controles sobre los diseños públicos, auditorías y sensibilidad

Todo lo que sigue se declaró en el [protocolo](../../datos/sexta-ronda/protocolo.md) antes de ejecutarse, con huellas en [cierre-previo.json](../../datos/sexta-ronda/cierre-previo.json).

## E3e · Ablación del selector (108 defectos públicos, netlists sin optimizar)

| Método | Verificados a 20 s | Verificados a 60 s |
|---|---:|---:|
| Selector completo | 99 | 102 |
| Poda y fusión, sin ordenación | 70 | 93 |
| Enumeración | 41 | 77 |

A 20 s, 29 defectos los verifica solo el selector completo y ninguno solo la poda (p ≈ 4 · 10⁻⁹); a 60 s, 9 y 0 (p ≈ 0,004). De la ventaja de 58 defectos sobre la enumeración a 20 s, 29 corresponden a la poda y la fusión y 29 a la ordenación. [Corridas](../../datos/sexta-ronda/e3e/corridas)

## E4 · Diseños públicos optimizados tras la inyección (120 defectos, dos variantes)

| Variante | Con nodo rectificable confirmado | Sin superviviente en simulación | Sin decidir | Selector, 20 s | Enumeración, 20 s | ABC, 20 s |
|---|---:|---:|---:|---:|---:|---:|
| D, `strash; dc2` | 94 | 21 | 5 | 76 | 51 | 0 |
| R, resyn2 | 86 | 26 | 6 | 71 | 46 | 0 |

- Denominador 120 (108 confirmatorios y 12 exploratorios). Los defectos sin superviviente no tienen ningún nodo AND que pase los 4.096 vectores. Los 5 y 6 sin decidir tuvieron consultas indeterminadas o más de doce supervivientes.
- Clasificación por muestreo de los parches del selector: 32 de 76 en D y 31 de 71 en R son de restauración. El resto usa señales que no coinciden con las entradas de la puerta original.
- El selector verifica todos los defectos que verifica la enumeración.
- ABC `runeco` agotó los 20 s en las 174 corridas en que tuvo sitios. En un control con 300 s sobre un caso que el selector repara con dos entradas primarias, ABC terminó a los 119 s con el mensaje «Support computation timed out after 120 sec». El cero describe a `runeco` con sus opciones por defecto frente a un netlist defectuoso que ya no comparte estructura con el sano. No se probaron otras opciones. [Casos](../../datos/sexta-ronda/e4/casos) · [Control](e4_abc_control.py)

## Reanálisis sin experimentos nuevos

- Parches sobre netlists sin optimizar, por nombres de señal: selector 59 restauración, 25 mismo nodo con otras señales y 15 otro nodo, de 99; ABC 41, 21 y 12, de 74. [Tabla](../../datos/sexta-ronda/r1-clases-parches-publicos.csv)
- Rectificabilidad a 16 bits separada: nodo alterado 98 de 117 (19 sin decidir) y 12 de 12; distractores 20 de 234 (3 sin decidir) y 11 de 24.
- Grado en los defectos de 8 bits que necesitan tres señales: grado uno en los 4 de D y los 6 de R.
- Ventana de cuatro señales factible en N: 90 con la regla de la campaña y 67 con la de distancia.
- Coste fijo de una llamada a `runeco`: entre 0,2 y 0,4 s.

## Límites

- E4 confirma hasta tres nodos por defecto y examina hasta doce supervivientes; el recuento de nodos rectificables es una cota inferior.
- La clasificación de restauración en E4 usa 4.096 vectores, no el dominio completo.
- E4 no tiene segunda pasada a 60 s.

## Auditoría de los certificados que quedaban sin revisar

Para cada certificado archivado se leyó en el registro de AMulet2 el orden de entradas asumido y se comprobó por SAT (`strash; fraig; dsat` sobre un miter construido en BLIF) la equivalencia del circuito reparado con el sano. [Tabla por certificado](../../datos/sexta-ronda/auditoria-certificados.csv) · [Script](auditar_certificados.py)

| Conjunto | Certificados | Orden esperado en el registro | Equivalentes al sano |
|---|---:|---:|---:|
| Ventanas de 8 señales, 16 bits | 8 | 8 | 8 |
| Ventanas de 16 señales, 16 bits | 8 | 8 | 8 |
| ABC con cuatro divisores (8 y 16 bits) | 164 | 164 | 164 |
| ABC con divisores ampliados | 106 | 106 | 106 |
| Extensión a 32 bits | 92 | 92 | 92 |

Control negativo: ocho mutantes (cuatro de 32 bits y cuatro de 16) salieron no equivalentes. Ninguna consulta quedó indeterminada. Con esto no queda ningún conjunto de certificados sin auditar.

## Comprobaciones adicionales

- Los 240 netlists públicos optimizados coinciden en huella con los de E4, son equivalentes por SAT a su mutante y no equivalentes al sano. [Tabla](../../datos/sexta-ronda/e4/equivalencia-mutante.csv) · [Script](e4_equivalencia_mutante.py)
- Reparaciones mínimas solo en salidas primarias a 8 bits: 0 en N, 8 en S, 7 en D y 8 en R.

## Sensibilidad y salidas primarias

**Sensibilidad de la regla de E1 a las reparaciones en salidas primarias.** Recuento sobre [resumen-por-caso.csv](../../datos/sexta-ronda/e1/resumen-por-caso.csv).

| Variante | Brecha / sin restauración | Solo en salida: en la brecha / sin restauración | Excluyéndolos | ¿Cumple la regla? |
|---|---:|---:|---:|---|
| D | 27 / 14 | 3 / 2 | 24 / 12 | Sí, en el umbral |
| R | 28 / 18 | 6 / 6 | 22 / 12 | No: la brecha queda por debajo de 24 |

La regla registrada, que cuenta las salidas como candidatas, se cumple. En la lectura más estricta se cumple en D y no en R. El artículo lo dice en resultados, discusión, conclusión y resumen.

**Salidas primarias a 16 bits.** En los defectos públicos optimizados sin nodo AND confirmado se examinaron las salidas: un defecto en D y uno en R tienen una salida rectificable. Sin ningún driver único de reparación quedan 20 (D) y 27 (R) de 120. [Tabla](../../datos/sexta-ronda/e4/salidas-primarias.csv) · [Script](e4_salidas.py)
