"""E6: ABC con especificación optimizada, nodo alterado en primer lugar y ordenación sola.

Protocolo: datos/revision-integracion/e6/protocolo.md. Se ejecuta en Ubuntu 24.04 (WSL2), como E3b, E3c y E4,
e importa sus programas sin cambios. Uso, desde la raíz:
  python3 -B analisis/revision_integracion/e6_controles.py prueba | sellar | lote [a b c]
"""
import datetime
import hashlib
import json
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIX = ROOT/"analisis"/"sexta_ronda"
sys.path.insert(0, str(SIX))
import e3_publico
import e3c_abc
import e4_publico_optimizado as e4

BASE = ROOT/"datos"/"sexta-ronda"
OUT = ROOT/"datos"/"revision-integracion"/"e6"
RANK = Path(__file__).resolve().parent/"selector_orden.jl"
PILOT = ("16bit-BP-DT-LF-stuck-1", "16bit-SP-DT-LF-rewire-2")
SEALED = ["datos/revision-integracion/e6/protocolo.md", "analisis/revision_integracion/e6_controles.py",
          "analisis/revision_integracion/selector_orden.jl", "analisis/piloto_selector/selector.jl",
          "analisis/piloto_16b/sintesis.jl", "datos/abc-eco/abc.rc"]
SEALED += [f"analisis/sexta_ronda/{n}.py" for n in ("e2_techo", "e3_publico", "e3c_abc", "e4_publico_optimizado")]
plain_equivalence = e3_publico.equivalence


def rows(path):
    return [l.split() for l in Path(path).read_text().splitlines()]


def text(gates):
    return "".join(" ".join(g)+"\n" for g in gates)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class RankWorker(e3_publico.Worker):
    def __init__(self):
        e3_publico.SELECTOR = RANK
        super().__init__()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"mutante.tsv").write_text("p0 BUF a0\np1 BUF zero\n")
            (root/"candidatos.tsv").write_text("p0 a0 b0\n")
            assert self.exchange(f"OPEN\t{root}\tordenacion\t{root}\t1") == "READY"
            for a, b in ((1, 0), (1, 1), (0, 1)):
                assert self.exchange(f"{a}\t{b}").startswith("patch")


def search(make, case, healthy, net, sites, initial, policy):
    worker = make()
    try:
        return e3_publico.arm(worker, case, healthy, net, sites, initial, policy)[0]
    finally:
        worker.stop()


def control_a(job):
    (_, case, hpath, net, _, _), variant = job
    dest = OUT/"a"/f"{case}-{variant}.json"
    if dest.exists():
        return json.loads(dest.read_text())
    old = json.loads((BASE/"e4"/"casos"/dest.name).read_text())
    healthy = rows(hpath)
    faulty = text(e4.optimize([l.split() for l in net.splitlines()], variant))
    assert sha(faulty.encode()) == old["sha_red"], dest.name
    spec = e4.optimize(healthy, variant)
    with tempfile.TemporaryDirectory() as tmp:
        assert plain_equivalence(healthy, spec, Path(tmp), time.monotonic()+300) is None
    # repair() lee `spec` como especificación; la aceptación se hace frente a la red sana original.
    e3c_abc.equivalence = lambda _, candidate, root, deadline: plain_equivalence(healthy, candidate, root, deadline)
    r = e3c_abc.repair(case, spec, faulty, old["rectificables"])
    rec = dict(variante=variant, grupo=old["grupo"], nodos=old["rectificables"], sha_especificacion=sha(text(spec).encode()), abc=r)
    dest.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return rec


def control_b(path):
    c = json.loads(path.read_text())
    dest = OUT/"b"/path.name
    if dest.exists():
        return json.loads(dest.read_text())
    healthy = rows(BASE/"e3b"/"redes"/c["diseno"]/"sana.tsv")
    sites = [c["punto"]]+[s for s in c["sitios"] if s != c["punto"]]
    assert sorted(sites) == sorted(c["sitios"])
    order = sorted(("selector", "enumeracion", "abc"), key=lambda m: sha(f"e6b/{c['caso']}/{m}".encode()))
    rec = dict(caso=c["caso"], diseno=c["diseno"], sitios=sites, orden=order)
    for m in order:
        if m == "abc":
            e3c_abc.equivalence = plain_equivalence
            rec[m] = e3c_abc.repair(c["caso"], healthy, c["mutante"], sites)
        else:
            rec[m] = search(e3_publico.Worker, c["caso"], healthy, c["mutante"], sites, tuple(c["inicial"]), m)
    dest.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return rec


def control_c(path):
    c = json.loads(path.read_text())
    dest = OUT/"c"/path.name
    if dest.exists():
        return json.loads(dest.read_text())
    healthy = rows(BASE/"e3b"/"redes"/c["diseno"]/"sana.tsv")
    rec = dict(caso=c["caso"], diseno=c["diseno"],
               ordenacion=search(RankWorker, c["caso"], healthy, c["mutante"], c["sitios"], tuple(c["inicial"]), "ordenacion"))
    dest.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return rec


def optimized_jobs():
    for c in e4.cases():
        for v in "DR":
            if json.loads((BASE/"e4"/"casos"/f"{c[1]}-{v}.json").read_text())["rectificables"]:
                yield c, v


def brief(r):
    return {m: (r[m]["outcome"], r[m]["wall"]) for m in ("selector", "enumeracion", "abc", "ordenacion") if m in r}


def main():
    for k in "abc":
        (OUT/k).mkdir(parents=True, exist_ok=True)
    mode = sys.argv[1]
    if mode == "prueba":
        for job in e4.cases():
            _, case, hpath, net, initial, _ = job
            if case not in PILOT:
                continue
            old = json.loads((BASE/"e3"/"corridas"/(case+".json")).read_text())
            for make, policy in ((e3_publico.Worker, "selector"), (RankWorker, "ordenacion"), (RankWorker, "selector")):
                r = search(make, case, rows(hpath), net, old["sites"], initial, policy)
                print(case, make.__name__, policy, r["outcome"], r["wall"], r["proposals"], "| E3 selector:", old["selector"]["proposals"], flush=True)
            for v in "DR":
                if json.loads((BASE/"e4"/"casos"/f"{case}-{v}.json").read_text())["rectificables"]:
                    print(case, v, brief(control_a((job, v))), flush=True)
    elif mode == "sellar":
        dest = OUT/"cierre-previo.json"
        assert not dest.exists() and not any((OUT/k).glob("*.json") for k in "bc" if any((OUT/k).glob("*.json")))
        seal = dict(fecha=datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                    prueba=[p.name for p in sorted((OUT/"a").glob("*.json"))],
                    sha256={n: sha((ROOT/n).read_bytes()) for n in SEALED})
        dest.write_text(json.dumps(seal, indent=1)+"\n")
        print(json.dumps(seal))
    else:
        for n, d in json.loads((OUT/"cierre-previo.json").read_text())["sha256"].items():
            assert sha((ROOT/n).read_bytes()) == d, n
        paths = sorted((BASE/"e3b"/"casos").glob("*.json"))
        assert len(paths) == 108
        plan = dict(a=(control_a, list(optimized_jobs())), b=(control_b, paths), c=(control_c, paths))
        assert len(plan["a"][1]) == 180
        for k in sys.argv[2:] or "abc":
            begin = time.monotonic()
            with ProcessPoolExecutor(6) as pool:
                for r in pool.map(plan[k][0], plan[k][1]):
                    print(k, r.get("caso") or r["abc"]["case"], r.get("variante", ""), brief(r), flush=True)
            print("control", k, "terminado en", round(time.monotonic()-begin), "s", flush=True)


if __name__ == "__main__":
    main()
