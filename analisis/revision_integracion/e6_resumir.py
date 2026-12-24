"""Resume E6 con los análisis de su protocolo (datos/revision-integracion/e6/protocolo.md).

Uso, desde la raíz: .venv/Scripts/python.exe -B -X utf8 analisis/revision_integracion/e6_resumir.py
"""
import hashlib
import json
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
B, OUT = ROOT/"datos"/"sexta-ronda", ROOT/"datos"/"revision-integracion"/"e6"
OK = "verificado_por_referencia"


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def signs(a, b):
    n, k = a+b, max(a, b)
    return min(1.0, 2*sum(comb(n, i) for i in range(k, n+1))/2**n) if n else 1.0


def paired(x, y):
    """Defectos verificados solo por x o solo por y, y la prueba exacta de signos bilateral."""
    a, b = len(x-y), len(y-x)
    return dict(solo_primero=a, solo_segundo=b, p=signs(a, b))


def by_design(x, y, design):
    count = lambda s, d: sum(design[c] == d for c in s)
    diff = [count(x, d)-count(y, d) for d in sorted(set(design.values()))]
    win, lose = sum(d > 0 for d in diff), sum(d < 0 for d in diff)
    return dict(gana=win, empata=len(diff)-win-lose, pierde=lose, p=signs(win, lose))


def main():
    for name, digest in load(OUT/"cierre-previo.json")["sha256"].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == digest, name
    result = dict(a={}, b={}, c={})
    for v in "DR":
        runs = {p.stem: load(p) for p in sorted((OUT/"a").glob(f"*-{v}.json"))}
        old = {k: load(B/"e4"/"casos"/f"{k}.json") for k in runs}
        assert len(runs) == dict(D=94, R=86)[v] and all(old[k]["abc"]["outcome"] != OK for k in runs)
        abc = {k for k, r in runs.items() if r["abc"]["outcome"] == OK}
        arms = {m: {k for k in runs if old[k][m]["outcome"] == OK} for m in ("selector", "enumeracion")}
        ends = [r["abc"]["outcome"] for r in runs.values()]
        result["a"][v] = dict(n=len(runs), abc=len(abc), selector=len(arms["selector"]), enumeracion=len(arms["enumeracion"]),
                              finales={e: ends.count(e) for e in sorted(set(ends))}, selector_abc=paired(arms["selector"], abc),
                              abc_enumeracion=paired(abc, arms["enumeracion"]),
                              selector_abc_por_diseno=by_design(arms["selector"], abc, {k: k.rsplit("-", 3)[0] for k in runs}))
    moved = {p.stem: load(p) for p in sorted((OUT/"b").glob("*.json"))}
    first = {k: load(B/"e3b"/"corridas"/f"{k}.json") for k in moved}
    abc0 = {k: load(B/"e3c"/"corridas"/f"{k}.json") for k in moved}
    assert len(moved) == 108
    design = {k: r["diseno"] for k, r in moved.items()}
    now = {m: {k for k, r in moved.items() if r[m]["outcome"] == OK} for m in ("selector", "enumeracion", "abc")}
    was = {m: {k for k, r in first.items() if r[m]["outcome"] == OK} for m in ("selector", "enumeracion")}
    was["abc"] = {k for k, r in abc0.items() if r["outcome"] == OK}
    site = lambda r, m: (r[m]["attempts"] if m == "abc" else r[m]["trace"])[-1]["sitio"]
    b = result["b"]
    b.update({m: dict(verificados=len(now[m]), posicion_original=len(was[m]), frente_a_original=paired(now[m], was[m]),
                      en_alterado=sum(site(moved[k], m) == moved[k]["sitios"][0] for k in now[m])) for m in now})
    for m in ("enumeracion", "abc"):
        b["selector_"+m] = paired(now["selector"], now[m])
        b[f"selector_{m}_por_diseno"] = by_design(now["selector"], now[m], design)
    main_test, grouped = b["selector_enumeracion"], b["selector_enumeracion_por_diseno"]
    b["ventaja_se_mantiene"] = main_test["p"] < .05 and main_test["solo_primero"] > main_test["solo_segundo"] and grouped["gana"] > grouped["pierde"]
    rank = {p.stem: load(p) for p in sorted((OUT/"c").glob("*.json"))}
    assert len(rank) == 108
    solo = {k for k, r in rank.items() if r["ordenacion"]["outcome"] == OK}
    prune = {p.stem for p in (B/"e3e"/"corridas").glob("*.json") if load(p)["s20"]["outcome"] == OK}
    e, p_, o, s = len(was["enumeracion"]), len(prune), len(solo), len(was["selector"])
    result["c"] = dict(enumeracion=e, poda=p_, ordenacion=o, selector=s,
                       poda_primero=[p_-e, s-p_], ordenacion_primero=[o-e, s-o], interaccion=s-o-p_+e,
                       selector_ordenacion=paired(was["selector"], solo), ordenacion_poda=paired(solo, prune),
                       ordenacion_enumeracion=paired(solo, was["enumeracion"]),
                       selector_ordenacion_por_diseno=by_design(was["selector"], solo, design))
    (OUT/"resumen.json").write_text(json.dumps(result, indent=1)+"\n", encoding="utf8", newline="\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
