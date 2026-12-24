ASPA supplementary measurements

For the signal-selection development pilot see datos/piloto-selector/protocolo.md,
panel.json, principal.csv and secundario.csv. Every run includes its terminal
state and proposal trace. Each accepted candidate has a companion archive with
its netlist, AIG and PAC proof. The top-level hashes also cover the input bank.
On the campaign Linux environment, python analisis/piloto_selector/auditar.py
principal (or secundario) rechecks every accepted proof and the eight-bit truth
tables. The scripts use Python with psutil and z3-solver. Set ASPA_PAC and
ASPA_AMULET to the native checker binaries if their locations differ. The
recorded live launcher uses Julia 1.12.4 under ~/.juliaup/bin and six physical
cores mapped to even-numbered logical CPUs. For a fresh live reproduction work
on a copy, move the recorded corridas directory aside and run ejecutar.py
principal and secundario from analisis/piloto_selector. Elapsed times and
counterexamples can vary. controls and summaries from the earlier paper follow.

For the revised candidate, localization, timing and ECO comparisons run
python analisis/resumir_revision_mayor.py after extraction. Standard Python
3.10+ suffices for these summaries. Each follow-up protocol records its
cohort and decision rule. An absent altered driver is coded as rank 0.
Empty counts denote incomplete traces; resource limits retain their official
outcome. Complete four-policy, site-omission, diagnosis and wider-window
archives include the workers' traces, returned examples and proof files.
Run python analisis/auditar_biblioteca.py and
python analisis/auditar_propuestas_directas.py to audit these records and
enumerate minimum support on every emitted minimum-support proposal.
The public transfer panel retains the authors' healthy-verifier verdicts,
the preliminary AMulet2 deadlines, each draw and all repair outcomes.
ABC's earlier four-divisor records are reused where described in its protocol.
Run python analisis/auditar_eco_ampliado.py to match adapter receipts to
the archived certified netlists and their proof/checker files.
Live experiments used external Linux tools; the summaries and proposal audits
operate on the archived records. The original environment's Z3 versions
can be queried via z3.get_version() and importlib.metadata.version("z3-solver").

Extract the archive and run python analisis/resumir_controles_tiempo.py
with Python 3.10 or later. It uses only the standard library. It reports
per-defect quartiles and medians for the warmed replay and the additional
32-defect simulation-screen experiment. Run python analisis/resumir_ronda3.py
for family totals, paired bootstrap intervals, archived path changes, phase
accounting, policy counts and row-permutation sensitivity. The inner archive
orden-filas-fuentes.zip contains the standalone Julia code and netlists, rows
and reference patch digests for the row-order experiment (see its README).
Run python analisis/resumir_ronda4.py for the exact signed-rank test and
the 16-signal batch timer partition. datos/campana-principal/protocolo.json
records the fixed PRNG seed. analisis/piloto_16b/redes.py provides
generate(arch, width) for the four main netlists; redes.csv gives their hashes.
SHA256SUMS lists the input hashes.

The manifest defines the defect identifier (caso), network (red), width
(ancho), stage (etapa) and mutation family (familia). The paired main
outcomes are in resultados-campana/pares.csv. The eight-bit exact reference
lists one row per site and support size; a nonempty coef denotes a solution.
In busqueda-soporte-ampliado, corridas.csv records the budgeted run,
costes.csv its local timers and visit types, and replay-local.csv the warmed
timings. Each warmed row identifies the defect, support limit, repetition,
position and policy (guiada = guided, fija = fixed). local_ns is the sum of
elapsed times over proposal rounds. bases_ns covers solving and classifying
or selecting a column in the basis loop. bases excludes forced-site
rejections; visitas includes them. Ratios divide by the recorded denominator
within each replay. Repetitions are technical replicates on WSL.

perfil-filtro/corridas.csv contains the 16 original common-launcher cases.
filtro-estratificado/corridas.csv contains the additional 32 cases. original
denotes unscreened verification and filtro denotes screening before Z3.
segundos records supervisor elapsed seconds; z3_llamadas counts calls on
complete runs. filtro-contraejemplos-omitidos.csv lists archived incorrect
proposals that passed the deterministic screen. This package reproduces
numerical summaries from recorded runs.

Optimized netlists and public designs (datos/sexta-ronda)

datos/sexta-ronda/protocolo.md declares each of these experiments before it
ran, and cierre-previo.json records the hashes fixed at that point. The
directories hold the per-case records: e1, the exact eight-bit analysis of
the four variants of each faulty netlist; e2, the rectifiability queries at
sixteen bits; e3, e3b, e3c, e3d and e3e, the public designs as injected
(exploratory panel, confirmatory panel, ABC, the 60-second pass and the
selector without ranking); e4, the public designs optimized after injection,
with the equivalence check of each optimized netlist against its mutant and
the scan of primary outputs. auditoria-certificados.csv lists the audit of
the archived certificates. The scripts are in analisis/sexta_ronda;
e1_resumir.py and e3b_resumir.py recompute summaries from the archived
records, and the resultado-*.md notes (in Spanish) state the counts and
their limits. The live experiments used ABC, AMulet2 and Pacheck2 under
Linux. File and column names are in Spanish (caso = defect, corridas = runs).

Corrected restoration test and later check (datos/revision-integracion, 22 December 2026)

Version 2 of this archive keeps every file of version 1 unchanged and adds
the directories below. For the eight-bit analysis, three sets of results are
kept apart:

datos/sexta-ronda/e1                      the registered batch, as it ran
datos/revision-integracion/e1-v2          the same 480 analyses with the
                                          restoration test corrected
datos/revision-integracion/testigos-2026-12-22
                                          repairs and one exclusion found
                                          after the batch, with their date

The registered batch examined one signal of each group of interchangeable
signals and missed three restorations; e1-v2/cambios-clasificacion.csv lists
them. The counts without restoration in resultado-e1.md are superseded by
analisis/revision_integracion/resultado-e1-v2.md, which gives the three sets
side by side and the commands. datos/revision-integracion/por-diseno holds the
public comparison grouped by design, and datos/revision-integracion/e5 the
search on the eight-bit gap, with its protocol and the hashes fixed before
the runs (cierre-previo.json). The main program of contrastar.py is the
audit of version 1 and needs the version 1 file; the other scripts only import
functions from it.

Version 3 (23 December 2026)

Version 3 keeps every file of version 2 unchanged and adds five files.
analisis/piloto_selector/selector_ablacion.jl is the source of the selector
without ranking; e5_resumir.py checks its hash, so that script stopped with an
error in version 2. analisis/piloto_ampliado/reparar.jl and
datos/piloto-8b/manifiesto.csv are inputs of ampliar.py.
posicion_nodo.py and por-diseno/posicion-nodo.json count the position of the
altered node among the three supplied nodes and the node reached in the runs
that failed in 20 seconds.

Notes on the hashes fixed before the runs (cierre-previo.json)

datos/sexta-ronda/protocolo.md grew by addition: each experiment was declared
at the end of the file before it ran. Each earlier hash of that file is the
hash of its first 6122, 8038, 9384, 10269 or 11163 bytes, and the last hash is
that of the whole file. The first hash of e1_optimizado.py belongs to a
version that is not kept. The field "adenda" of the same file gives the reason
for the change and the hash of the version in this archive.

Environment

The experiments outside datos/revision-integracion ran under Ubuntu 24.04 on
WSL2. The scripts in analisis/revision_integracion ran with Python for Windows
on the same host. Of these, e5_brecha.py used Julia 1.12.4 for Windows, and
e1_corregido.py and e5_brecha.py called ABC through WSL2.

Version 4 (23 December 2026)

Version 4 keeps every file of version 3 unchanged and adds:

datos/revision-integracion/PROTOCOLS-EN.md    English summary of the protocols
datos/revision-integracion/por-familia.json   limit of the repair by family of
                                              fault (por_familia.py)
datos/revision-integracion/e6                 three controls on the public
                                              designs: ABC with an optimized
                                              specification (a), altered node in
                                              first place (b), and ranking
                                              without the other steps (c)

The controls ran under Ubuntu 24.04 on WSL2 with e6_controles.py, after the
protocol in e6/protocolo.md; e6_resumir.py recomputes e6/resumen.json from the
records. The article calls "planned batch" what this archive calls registered
batch. The protocols and hashes were stored locally and not in a public
registry.

Version 5 (23 December 2026)

Version 5 is the version to cite. It does not redistribute the netlists of the
20 public multipliers of RevSCA-2.0 nor the faulty and repaired netlists made
from them, because that repository states "All Rights Reserved" and gives no
licence. The archive no longer depends on where the article is published: three
scripts use neutral output folders, a packaging script was left out, and
resultado-revision-access.md became resultado-controles-publicos.md without the
replies to internal reviews. The records are unchanged. Versions 1 to 4 were
internal and were not published.

datos/redes-externas/diferencias.json   for each withheld file, the lines that
                                        differ from the public design, the pin
                                        order and the SHA-256 of the full file
analisis/reconstruir_redes.py           downloads the public designs at a fixed
                                        commit and rebuilds the withheld files

Run python analisis/reconstruir_redes.py from the root of the archive before
any script that reads those netlists. Of the scripts that summarize results,
only analisis/revision_integracion/posicion_nodo.py needs them. por_diseno.py,
in the same folder, also draws a figure in figuras and needs matplotlib. The
withheld files are sana.tsv in datos/redes-publicas and
datos/sexta-ronda/e3b/redes, the cases in datos/sexta-ronda/e3b/casos, the
repaired netlists in datos/sexta-ronda/e3/corridas and e3b/corridas, and the
.tsv netlists inside the 12 archives of datos/redes-publicas. The rebuilt files
are byte-identical to those used in the study; the 12 archives are rebuilt with
identical members in a new container, so their entry in SHA256SUMS then no
longer applies.

Notes for readers

datos/sexta-ronda/protocolo.md names a journal considered when it was written.
The text is kept because its hash was fixed before the runs; it says nothing
about where the study was submitted.

Licences: LICENSE (MIT) for the scripts, LICENSE-DATA.md (CC BY 4.0) for the
data and documents. THIRD-PARTY.md lists what these licences do not cover.
