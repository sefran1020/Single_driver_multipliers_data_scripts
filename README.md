# Single-driver repair of unsigned multipliers: node, signal and search limits

Scripts, protocols and summary tables of the study. The full per-case records are in the data archive
`aspa-supplementary-data-v5.zip` (DOI: [10.5281/zenodo.25611952](https://doi.org/10.5281/zenodo.25611952)).

A faulty multiplier can sometimes be repaired by replacing the function that drives one net. When this fails, the cause may be
the node, the signals that the new function may read, or the search. The study separates these causes.

| Question | Where the counts are |
|---|---|
| RQ1. Is the limit the node, the signals or the degree? 120 eight-bit defects, evaluated on all 65,536 inputs, before and after logic optimization | `datos/revision-integracion/e1-v2`, `testigos-2026-12-22`, `por-familia.json` |
| RQ2. Does the way candidates are chosen change how many defects are repaired? 237 generated defects and 108 public ones | `datos/resultados-campana`, `datos/comparacion-biblioteca`, `datos/sexta-ronda/e3b`, `datos/revision-integracion/e5` |
| RQ3. Do the answers hold on multipliers by other authors? 120 defects in the 20 public 16-bit designs of RevSCA-2.0 | `datos/sexta-ronda/e4`, `datos/revision-integracion/por-diseno`, `e6` |

## Contents

- `analisis/`: Python and Julia scripts, with the same paths as in the data archive.
- `datos/`: protocols, manifests, hashes fixed before the runs and summary tables. `datos/revision-integracion/PROTOCOLS-EN.md` summarizes the protocols in English.
- `README-data.txt`: guide to the data archive, by version.

File and column names are in Spanish: *caso* is defect, *corridas* runs, *sitio* node, *soporte* support, *guiada* guided, *fija*
fixed order, *atasco* stuck-at, *inversión* inversion, *reconexión* reconnection, *sustitución* gate substitution, *resumen* summary. `datos/sexta-ronda/protocolo.md`
names a journal considered when it was written; the text is kept because its hash was fixed before the runs.

## Reproduce the summaries

1. Extract the data archive over a copy of this repository. The paths coincide.
2. With Python 3.10 or later, from the root:

```
python analisis/revision_integracion/e1_v2_resumir.py    # eight-bit analysis (RQ1)
python analisis/revision_integracion/posteriores.py      # later check
python analisis/revision_integracion/e5_resumir.py       # search on the eight-bit gap (RQ2)
python analisis/sexta_ronda/e3b_resumir.py               # confirmatory public panel (RQ2)
python analisis/revision_integracion/por_familia.py      # limit by family of fault
python analisis/revision_integracion/e6_resumir.py       # later controls
```

These six use the standard library only. They recompute the tables from the recorded runs; they do not repeat the experiments.

## Public designs

The RevSCA-2.0 netlists are not redistributed here (see `THIRD-PARTY.md`). To rebuild the files made from them, after step 1:

```
python analisis/reconstruir_redes.py
```

The script downloads the 20 designs at a fixed commit, applies the stored differences and checks every file against its SHA-256.

## Run the experiments again

The experiments ran under Ubuntu 24.04 on WSL2 (Intel Core i7-13620H) with Julia 1.12.4, Berkeley ABC, AMulet2 (`35e21b4`), Pacheck2 (`3bcaa1a`)
and the packages in `requirements.txt`. Set `ASPA_AMULET` and `ASPA_PAC` to the checker binaries. Times, and the results that
depend on a time limit, can vary between machines.

## Scope

Single faults in unsigned multipliers; exact analysis at eight bits only. No published algebraic rectifier was run. The protocols and
hashes were stored on the authors' computer and not in a public registry.

## Licence and citation

Scripts: MIT (`LICENSE`). Data and documents: CC BY 4.0 (`LICENSE-DATA.md`). Third-party material: `THIRD-PARTY.md`.
To cite, see `CITATION.cff`.
