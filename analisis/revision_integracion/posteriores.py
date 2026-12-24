"""Comprobaciones posteriores a la campaña E1, con fecha y separadas de sus resultados.

La campaña dejó casos abiertos al alcanzar el tope de 300.000 ramas por sitio. La auditoría del
22 de diciembre de 2026 halló tres reparaciones de tres señales y una prueba de que la salida p12
no admite soportes de hasta tres. Este programa las vuelve a comprobar por simulación completa,
las guarda con las huellas de las redes y calcula los estimadores con y sin ellas.

Entrada: datos/revision-integracion/e1-v2 (campaña con clasificador corregido; no se modifica).
Salida:  datos/revision-integracion/testigos-2026-12-22.
Uso:     .venv/Scripts/python.exe -B -X utf8 analisis/revision_integracion/posteriores.py
"""
import csv
import hashlib
import json
from itertools import combinations

import e1_v2_resumir as resumen
from contrastar import EXTRA, INPUTS, OUTPUT_CASE, check_patch, optimize
from contrastar import e1

V2 = resumen.OUT
OUT = V2.parent/"testigos-2026-12-22"
DATE = "2026-12-22"
FUNCTIONS = {"g0422": ("x XOR y XOR z", lambda x, y, z: x ^ y ^ z),
             "g0412": ("NOT (x XOR y XOR z)", lambda x, y, z: e1.ONE ^ x ^ y ^ z),
             "g0536": ("NOT mayoría(x, y, z)", lambda x, y, z: e1.ONE ^ ((x & y) | (y & z) | (x & z)))}


def load(row, variant):
    """Red optimizada del caso, con su huella cotejada, y todo lo necesario para examinar sus sitios."""
    record = json.loads((V2/"casos"/f"{row['caso']}-{variant}.json").read_text(encoding="utf8"))
    _, mutant, restore = e1.mutant(row)
    gates = optimize(mutant, variant)
    assert hashlib.sha256("".join(" ".join(g)+"\n" for g in gates).encode()).hexdigest() == record["sha_red"]
    base = e1.simulate(gates)
    _, fanout, order = e1.structure(gates, {g[0]: g[2] for g in gates if g[1] == "NOT"})
    index = {g[0]: i for i, g in enumerate(gates)}
    sites = {}
    for site in record["rectificables"]:
        name = site["sitio"]
        illegal = e1.cone(fanout, name)
        legal = [w for w in order if w not in illegal and w != "aux_inv" and not w.startswith("p")]
        p, q = (e1.forced(gates, base, index[name], v) for v in (0, e1.ONE))
        assert not p & q
        sites[name] = (p, q, legal)
    return record, gates, base, restore, index, sites


def repair(row, variant, name, wires):
    record, gates, base, restore, index, sites = load(row, variant)
    assert all(s["card"] is None and not s["w4"] for s in record["rectificables"])
    # Mínimo: ningún par de señales legales sirve en ningún sitio rectificable del defecto.
    for p, q, legal in sites.values():
        cols = list({min(base[w], base[w] ^ e1.ONE) for w in legal})
        assert not any(e1.separated(pair, p, q) for pair in combinations(cols, 2))
    p, q, legal = sites[name]
    assert set(wires) <= set(legal)
    cols = [base[w] for w in wires]
    text, fn = FUNCTIONS[name]
    check_patch(gates, index[name], fn(*cols))
    # Sin restauración: en ningún sitio hay un soporte de tres señales iguales a entradas sanas.
    for p2, q2, legal2 in sites.values():
        pins = {min(base[w], base[w] ^ e1.ONE) for w in legal2 if base[w] in restore}
        assert not any(e1.separated(group, p2, q2) for group in combinations(pins, 3))
    return dict(tipo="reparacion", fecha=DATE, caso=row["caso"], variante=variant, sha_red=record["sha_red"],
                sitio=name, soporte=list(wires), funcion=text, cardinalidad_minima=3,
                grado_en_este_soporte=e1.degree(cols, p, q), restauracion=0, sitio_salida=0,
                productos_erroneos_antes=e1.wrong(base).bit_count(), productos_erroneos_despues=0)


def exclusion(row, variant):
    record, gates, base, _, _, sites = load(row, variant)
    (name, (p, q, legal)), = sites.items()
    assert name == "p12"
    mask = sum(1 << j for j in INPUTS)
    cols = list({min(base[w] & mask, ~base[w] & mask) for w in legal})
    # Un soporte válido en todas las entradas lo sería también en estas 29.
    assert not e1.supports(cols, p & mask, q & mask, 3, [e1.BRANCH_CAP])
    return dict(tipo="exclusion", fecha=DATE, caso=row["caso"], variante=variant, sha_red=record["sha_red"],
                sitio=name, cardinalidad_excluida=3, entradas_256a_mas_b=list(INPUTS))


def main():
    bank = {r["caso"]: r for r in e1.bank()}
    evidence = [repair(bank[c], v, s, wires) for (c, v), (s, *wires) in EXTRA.items()]
    evidence += [exclusion(bank[OUTPUT_CASE], v) for v in "DR"]
    with (V2/"resumen-por-caso.csv").open(encoding="utf8", newline="") as f:
        campaign = [{k: int(v) if v.isdigit() else v for k, v in r.items()} for r in csv.DictReader(f)]
    found = {(t["caso"], t["variante"]): t for t in evidence}
    later = []
    for r in campaign:
        t = found.get((r["caso"], r["variante"]))
        r = dict(r, evidencia="campana")
        if t:
            r.update(tope=0, evidencia=f"posterior {DATE}")
        if t and t["tipo"] == "reparacion":
            assert not r["e3"] and not r["w4"]
            r.update(e3=1, card=3, grado=t["grado_en_este_soporte"], brecha=1, nr=1, mixto=0, sitio_salida=0)
        later.append(r)
    table = resumen.table(later)
    got = {t["variante"]: (t["nr"], t["brecha"], t["nr_interna"], t["brecha_interna"], t["e3"]) for t in table}
    assert got["S"] == (5, 25, 4, 21, 81) and got["D"] == (12, 27, 10, 24, 66) and got["R"] == (19, 30, 13, 24, 66), got
    # Quitar las filas posteriores debe devolver la campaña.
    original = json.loads((V2/"resumen.json").read_text(encoding="utf8"))
    assert resumen.table(campaign) == original
    OUT.mkdir(parents=True, exist_ok=True)
    dump = lambda name, x: (OUT/name).write_text(json.dumps(x, indent=1, ensure_ascii=False)+"\n", encoding="utf8", newline="\n")
    dump("testigos.json", evidence)
    dump("resumen.json", table)
    resumen.write(OUT/"resumen-por-caso.csv", later)
    for t in evidence:
        print({k: v for k, v in t.items() if k not in ("sha_red", "entradas_256a_mas_b")})
    for t in table:
        print(t)


if __name__ == "__main__":
    main()
