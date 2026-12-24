"""E5: selector, poda y enumeración sobre los defectos de la brecha de ocho bits, con las señales del análisis exacto.

Protocolo: datos/revision-integracion/e5/protocolo.md. Uso, desde la raíz:
  .venv/Scripts/python.exe -B -X utf8 analisis/revision_integracion/e5_brecha.py {sellar|probar|lote|acceso|resumir}
Variable JULIA: ejecutable de Julia 1.12 (por defecto, el del PATH).
"""
import csv
import hashlib
import json
import os
import queue
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from contrastar import EXTRA, e1, optimize

ROOT = Path(__file__).resolve().parents[2]
REV = ROOT/"datos"/"revision-integracion"
OUT = REV/"e5"
PILOT = ROOT/"analisis"/"piloto_selector"
ARMS = ("selector", "poda", "enumeracion")
BUDGETS = (20, 60)
OK, LATE = "verificado", "tiempo_agotado"


class Limit(Exception):
    pass


class Worker:
    """Proceso de Julia; un hilo lee sus respuestas porque Windows no admite select sobre tuberías."""
    def __init__(self, warm):
        julia = os.environ.get("JULIA") or shutil.which("julia")
        # selector_ablacion.jl es selector.jl más la política "poda"; las otras dos son idénticas.
        self.proc = subprocess.Popen([julia, "--startup-file=no", "--threads=1", str(PILOT/"selector_ablacion.jl")],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf8")
        self.lines = queue.Queue()
        threading.Thread(target=lambda: [self.lines.put(x) for x in self.proc.stdout], daemon=True).start()
        for policy in ARMS:
            with tempfile.TemporaryDirectory() as tmp:
                self.open(warm, tmp, policy, None)
                for pair in warm["calentamiento"]:
                    self.ask(pair, None)

    def exchange(self, line, deadline):
        self.proc.stdin.write(line+"\n")
        self.proc.stdin.flush()
        try:
            wait = 600 if deadline is None else max(0, deadline-time.monotonic())
            return self.lines.get(timeout=wait).rstrip("\r\n")
        except queue.Empty:
            raise Limit from None

    def open(self, case, folder, policy, deadline):
        root = Path(folder)
        (root/"mutante.tsv").write_text(case["red"], encoding="utf8", newline="\n")
        (root/"candidatos.tsv").write_text(" ".join([case["sitio"]]+case["senales"])+"\n", encoding="utf8", newline="\n")
        assert self.exchange(f"OPEN\t{root}\t{policy}\t{root}\t{e1.W}", deadline) == "READY"

    def ask(self, pair, deadline):
        return self.exchange(f"{pair[0]}\t{pair[1]}", deadline).split("\t")

    def stop(self):
        self.proc.kill()
        self.proc.wait()


def gap(variants):
    with (REV/"testigos-2026-12-22"/"resumen-por-caso.csv").open(encoding="utf8", newline="") as f:
        return [r for r in csv.DictReader(f) if r["brecha"] == "1" and r["variante"] in variants]


def permutation(key):
    order = list(range(e1.NIN))
    random.Random(f"e5/{key}").shuffle(order)
    return order


def first_wrong(values, order):
    bad = e1.wrong(values).to_bytes(e1.NIN >> 3, "little")
    return next((i for i in order if bad[i >> 3] >> (i & 7) & 1), None)


def prepare(name, variant):
    """Red optimizada, nodo de soporte mínimo, señales legales y netlist reordenado."""
    row = next(r for r in e1.bank() if r["caso"] == name)
    record = json.loads((REV/"e1-v2"/"casos"/f"{name}-{variant}.json").read_text(encoding="utf8"))
    _, mutant, restore = e1.mutant(row)
    gates = optimize(mutant, variant)
    assert hashlib.sha256("".join(" ".join(g)+"\n" for g in gates).encode()).hexdigest() == record["sha_red"]
    if (name, variant) in EXTRA:
        site, card, minimal = EXTRA[name, variant][0], 3, [EXTRA[name, variant][0]]
    else:
        card = min(s["card"] for s in record["rectificables"] if s["card"] is not None)
        minimal = [s["sitio"] for s in record["rectificables"] if s["card"] == card]
        site = minimal[0]
    source = {g[0]: g[2] for g in gates if g[1] == "NOT"}
    _, fanout, order = e1.structure(gates, source)
    illegal = e1.cone(fanout, site)
    inside = lambda g: source.get(g[0], g[0]) in illegal
    moved = [g for g in gates if not inside(g)]+[g for g in gates if g[0] == site]
    moved += [g for g in gates if inside(g) and g[0] != site]
    a, b = e1.simulate(gates), e1.simulate(moved)
    assert len(moved) == len(gates) and all(a[k] == b[k] for k in a)
    position = {g[0]: i for i, g in enumerate(gates)}
    legal = [w for w in order if w not in illegal and w != "aux_inv" and not w.startswith("p")]
    case = dict(clave=f"{name}-{variant}", caso=name, variante=variant, sitio=site, card=card, minimos=minimal,
                origen="posterior" if (name, variant) in EXTRA else "lote", senales=legal,
                posteriores=[w for w in legal if position.get(w, -1) > position[site]],
                red="".join(" ".join(g)+"\n" for g in moved))
    return case, gates, restore


def pair(i):
    return i >> e1.W, i & (e1.NIN >> e1.W)-1


def arm(worker, case, order, restore, policy, budget):
    values = e1.simulate([g.split() for g in case["red"].splitlines()])
    example, examples, fits, support = first_wrong(values, order), [], 0, None
    with tempfile.TemporaryDirectory() as tmp:
        begin = time.monotonic()
        deadline = begin+budget
        try:
            worker.open(case, tmp, policy, deadline)
            while True:
                examples.append(example)
                answer = worker.ask(pair(example), deadline)
                assert answer[0] == "patch", (case["clave"], policy, answer)  # agotarse contradice E1
                fits += int(answer[1])
                support = answer[3].split(",") if answer[3] else []
                assert answer[2] == case["sitio"] and set(support) <= set(case["senales"])
                patched = [g.split() for g in (Path(tmp)/"propuesta.tsv").read_text(encoding="utf8").splitlines()]
                example = first_wrong(e1.simulate(patched), order)
                if example is None:
                    outcome = OK
                    break
                assert example not in examples
        except Limit:
            outcome = LATE
        wall = time.monotonic()-begin
    if wall > budget:
        outcome = LATE
    rec = dict(resultado=outcome, segundos=round(wall, 3), propuestas=len(examples), ajustes=fits)
    if outcome == OK:
        rec.update(soporte=support, restauracion=int(bool(support) and all(values[w] in restore for w in support)),
                   usa_posterior=int(any(w in case["posteriores"] for w in support)))
    return rec


STATE = {}


def run(key):
    name, variant = key
    dest = OUT/("prueba" if variant == "S" else "corridas")/f"{name}-{variant}.json"
    if dest.exists():
        return json.loads(dest.read_text(encoding="utf8"))
    if "calor" not in STATE:
        warm, _, _ = prepare(*probes()[0])
        order = permutation("calentamiento")
        values = e1.simulate([g.split() for g in warm["red"].splitlines()])
        bad = e1.wrong(values).to_bytes(e1.NIN >> 3, "little")
        warm["calentamiento"] = [pair(i) for i in order if bad[i >> 3] >> (i & 7) & 1][:3]
        STATE["calor"] = warm
    case, _, restore = prepare(name, variant)
    order = permutation(case["clave"])
    arms = sorted(ARMS, key=lambda m: hashlib.sha256(f"e5/{case['clave']}/{m}".encode()).digest())
    rec = {k: case[k] for k in ("caso", "variante", "origen", "sitio", "card")}
    rec.update(n_senales=len(case["senales"]), n_posteriores=len(case["posteriores"]), orden=arms, brazos={})
    for policy in arms:
        rec["brazos"][policy] = {}
        for budget in BUDGETS:
            worker = STATE.pop("julia", None) or Worker(STATE["calor"])
            result = arm(worker, case, order, restore, policy, budget)
            rec["brazos"][policy][str(budget)] = result
            if result["resultado"] == OK:
                STATE["julia"] = worker
                break
            worker.stop()  # tras un vencimiento el proceso sigue ocupado
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, indent=1), encoding="utf8", newline="\n")
    tmp.replace(dest)
    return rec


def probes():
    used = {r["caso"] for r in gap("DR")}
    return [(r["caso"], "S") for r in gap("S") if r["caso"] not in used][:2]


def access(key):
    """¿Queda reparación de hasta tres señales si solo se leen las anteriores al nodo en el netlist?"""
    case, gates, _ = prepare(*key)
    base = e1.simulate(gates)
    index = {g[0]: i for i, g in enumerate(gates)}
    _, fanout, order = e1.structure(gates, {g[0]: g[2] for g in gates if g[1] == "NOT"})
    best, capped = None, 0
    for site in case["minimos"]:
        illegal = e1.cone(fanout, site)
        p, q = (e1.forced(gates, base, index[site], v) for v in (0, e1.ONE))
        care = p | q
        cols = {min(base[w] & care, ~base[w] & care) for w in order
                if w not in illegal and not w.startswith("p") and index.get(w, -1) < index[site]}
        cols = sorted(cols-{0})
        budget = [e1.BRANCH_CAP]
        try:
            for size in range(1, 4):
                if e1.supports(cols, p, q, size, budget):
                    best = min(best or 9, size)
                    break
        except OverflowError:
            capped = 1
    return dict(caso=case["caso"], variante=case["variante"], card_legal=case["card"], card_anterior=best or "",
                tope=capped, nodos=len(case["minimos"]))


def seal():
    dest = OUT/"cierre-previo.json"
    assert not dest.exists() and not (OUT/"corridas").exists(), "el sello debe preceder a toda corrida"
    files = [OUT/"protocolo.md", Path(__file__), PILOT/"selector.jl", PILOT/"selector_ablacion.jl",
             ROOT/"analisis/piloto_16b/sintesis.jl", REV/"testigos-2026-12-22/resumen-por-caso.csv"]
    keys = [(r["caso"], r["variante"]) for r in gap("DR")]
    assert Counter(v for _, v in keys) == {"D": 27, "R": 30}
    dest.write_text(json.dumps(dict(fecha=time.strftime("%Y-%m-%dT%H:%M:%S%z"), prueba=probes(), casos=keys,
                                    sha256={p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}),
                               indent=1)+"\n", encoding="utf8", newline="\n")
    print(dest.read_text(encoding="utf8")[-900:])


def main(mode):
    if mode == "sellar":
        return seal()
    keys = [(r["caso"], r["variante"]) for r in gap("DR")]
    if mode == "acceso":
        with ProcessPoolExecutor(10) as pool:
            rows = list(pool.map(access, keys))
        with (OUT/"acceso.csv").open("w", newline="", encoding="utf8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        for v in "DR":
            print(v, Counter((r["card_legal"], r["card_anterior"], r["tope"]) for r in rows if r["variante"] == v))
        return
    if mode == "probar":
        keys = probes()
    (OUT/("prueba" if mode == "probar" else "corridas")).mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(2 if mode == "probar" else 6) as pool:
        for r in pool.map(run, keys):
            print(r["caso"], r["variante"], r["card"], r["n_senales"],
                  {m: [(b, x["resultado"], x["segundos"], x["propuestas"]) for b, x in a.items()] for m, a in r["brazos"].items()}, flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
