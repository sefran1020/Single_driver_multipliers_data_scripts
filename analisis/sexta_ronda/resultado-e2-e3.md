# Sexta ronda · E2 y E3 · Dieciséis bits y diseños públicos

[Protocolo](../../datos/sexta-ronda/protocolo.md) · [Huellas previas](../../datos/sexta-ronda/cierre-previo.json) · [E2, registros](../../datos/sexta-ronda/e2/casos) · [E3, registros](../../datos/sexta-ronda/e3/corridas)

## E2 · Techo de rectificabilidad en los sitios suministrados

| Grupo | Defectos | Sitios | Rectificables (UNSAT) | No rectificables, con testigo reproducido | Indeterminados a 60 s |
|---|---:|---:|---:|---:|---:|
| Campaña, 16 bits | 117 | 351 | 118 | 211 | 22 |
| RevSCA, 16 bits | 12 | 36 | 23 | 13 | 0 |

- El sitio mutado quedó confirmado como rectificable en 98 de 117 defectos propios y en los 12 públicos. Ningún sitio mutado fue refutado. Los 19 restantes vencieron el plazo; todos pertenecen a la red por filas. Ese sitio es rectificable por construcción, de modo que el vencimiento describe al resolutor.
- De los 211 testigos, 210 salieron de 4.096 vectores de simulación y uno de ABC. Los 13 de RevSCA salieron de simulación.
- En los 12 defectos públicos el nodo no era el límite. Los siete agotados y los cinco vencimientos del ensayo anterior se deben a las señales de la ventana o al verificador.

## E3 · Defectos públicos con el conjunto ampliado

Aceptación de segundo nivel: equivalencia por SAT de ABC (`strash; fraig; dsat`) frente a la red sana validada por RevSCA-2.0, con reproducción de cada contraejemplo. No es un certificado PAC. Presupuesto de 20 s por brazo, entre 1.548 y 3.769 señales elegibles por sitio.

| Brazo | Verificados por referencia | Plazo vencido |
|---|---:|---:|
| Selector por contraejemplos | 10 de 12 | 2 |
| Enumeración por cardinalidad | 5 de 12 | 7 |

- Con ventanas de cuatro señales ninguno de los 12 había obtenido certificado. Con el conjunto ampliado el selector verifica 10.
- Los cinco verificados por la enumeración también lo son por el selector. Hay cinco pares discordantes, todos a favor del selector (prueba exacta de signos bilateral, p = 0,0625).
- Las diez reparaciones usan dos o tres señales.

## Límites

- El protocolo preveía la enumeración; el brazo del selector se añadió en el script antes del lote para conservar el diseño pareado del piloto. La diferencia entre brazos es exploratoria: doce defectos, dos diseños y un plazo de 20 s. La regla del piloto cerró la vía de superioridad sobre los diseños propios y esta observación no la reabre sin un conjunto independiente declarado de antemano.
- No se controló la memoria por brazo ni se fijó la afinidad de CPU como en el piloto.
- Los controles previos de E3 fueron sano frente a sano y sano frente a mutante. Las propias reparaciones verificadas ejercen el caso positivo no trivial.
- Sigue sin ejecutarse la comparación con un rectificador algebraico publicado.

## E3b · Ampliación confirmatoria

**La diferencia de E3 queda confirmada según la regla declarada.** Conjunto independiente: los otros 18 multiplicadores sin signo de 16 bits de RevSCA-2.0, 108 defectos, entre 1.196 y 4.816 señales elegibles por sitio, 20 s por brazo. La declaración y las huellas se registraron antes del lote. [Declaración](../../datos/sexta-ronda/protocolo.md) · [Pares](../../datos/sexta-ronda/e3b/pares.csv) · [Resumen](../../datos/sexta-ronda/e3b/resumen.json) · [Manifiesto de diseños](../../datos/sexta-ronda/e3b/manifiesto.json)

| Brazo | Verificados por referencia, de 108 | Atascos, de 54 | Reconexiones, de 54 |
|---|---:|---:|---:|
| Selector por contraejemplos | 99 | 47 | 52 |
| Enumeración por cardinalidad | 41 | 20 | 21 |

- Pares discordantes: 58 a favor del selector y ninguno a favor de la enumeración (prueba exacta de signos bilateral, p ≈ 7 · 10⁻¹⁸). En los 58 la enumeración agotó el plazo. Nueve defectos vencieron en ambos brazos.
- Por diseño, el selector verifica más defectos en los 18 (p ≈ 7,6 · 10⁻⁶).
- El orden de ejecución de los brazos no cambia el resultado: 52 frente a 20 cuando el selector va primero y 47 frente a 21 cuando va segundo.
- De las 99 reparaciones del selector, 98 usan dos señales y una usa una.

**Alcance de la afirmación.** Ventaja del selector frente a una enumeración por orden del netlist cuando el conjunto tiene miles de señales y el plazo es de 20 s. No es una comparación con ABC ni con un rectificador publicado. Los defectos son atascos y reconexiones sobre netlists sin optimizar, y las reparaciones de dos señales son compatibles con restaurar la puerta original. La aceptación es de segundo nivel. No se controló memoria ni afinidad de CPU.

## E3c · ABC con el mismo protocolo

Declaración y huellas registradas antes del lote. [Declaración](../../datos/sexta-ronda/protocolo.md) · [Pares](../../datos/sexta-ronda/e3c/pares.csv) · [Corridas](../../datos/sexta-ronda/e3c/corridas) · [Adaptador](e3c_abc.py)

| Método, 20 s por defecto | Verificados, de 108 (E3b) | Verificados, de 12 (E3) |
|---|---:|---:|
| Selector por contraejemplos | 99 | 10 |
| ABC `runeco`, divisores legales | 74 | 8 |
| Enumeración por cardinalidad | 41 | 5 |

- En los 108, 31 defectos los verifica solo el selector y 6 solo ABC (prueba exacta de signos bilateral, p ≈ 4 · 10⁻⁵, descriptiva). Tres defectos quedan sin verificar por los tres métodos.
- Los 34 fallos de ABC son vencimientos del plazo. Los parches verificados de ABC usan dos señales en 72 de 74 casos.
- Los 34 vencimientos ocurren dentro de `runeco`, antes de entregar un parche para el sitio en curso. La verificación no consumió el plazo en ningún caso.
- ABC entregó 19 parches constantes que la equivalencia refutó. En los 19 el sitio no tiene efecto sobre las salidas del netlist defectuoso (comprobado con 4.096 vectores): el atasco lo dejó desconectado. Tras la refutación ABC pasó al sitio siguiente y 14 de esos defectos acabaron verificados.
- Comprobación cruzada con E2 en los 12 defectos de E3: las 16 respuestas clasificables de ABC coinciden con el veredicto de rectificabilidad por sitio, sin discrepancias.

**Alcance.** La comparación es de cobertura bajo un plazo de 20 s y no de calidad del método. ABC recibe la red sana como especificación, arranca dentro del reloj y resuelve un problema más general. El selector trabaja con contraejemplos y un proceso caliente. Con un plazo mayor la cobertura de ABC puede cambiar; no se midió.

## E3d · Sensibilidad al plazo, 60 s

Declaración y huellas registradas antes del lote. Se repitieron los pares no verificados a 20 s: 9 del selector, 34 de ABC y 67 de la enumeración. [Declaración](../../datos/sexta-ronda/protocolo.md) · [Corridas](../../datos/sexta-ronda/e3d/corridas) · [Resumen](../../datos/sexta-ronda/e3d/resumen.json)

| Método | Verificados a 20 s, de 108 | Verificados a 60 s, de 108 |
|---|---:|---:|
| Selector por contraejemplos | 99 | 102 |
| ABC `runeco`, divisores legales | 74 | 89 |
| Enumeración por cardinalidad | 41 | 77 |

- **La ordenación se mantiene y las distancias se reducen.** A 60 s, 18 defectos los verifica solo el selector y 5 solo ABC (prueba exacta de signos bilateral, p ≈ 0,011). Frente a la enumeración, 25 solo el selector y ninguno solo la enumeración (p ≈ 6 · 10⁻⁸).
- Un defecto queda sin verificar por los tres métodos. Los 19 fallos de ABC a 60 s siguen siendo vencimientos dentro de `runeco`.
- Cinco repeticiones terminaron en menos de 20 s (entre 18,9 y 20,0 s): son casos en el borde del plazo anterior y muestran la variación de reloj entre ejecuciones.
- La ventaja del selector depende del plazo. Es mayor con plazos cortos; con 60 s la enumeración recupera 36 defectos y ABC 15. No se probó ningún plazo mayor.
