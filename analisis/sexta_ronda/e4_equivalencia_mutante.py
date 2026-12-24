"""Formal check that each optimized public faulty netlist of E4 is equivalent to its mutant (SAT miter)."""
import csv
import hashlib
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e4_publico_optimizado as e4
from auditar_certificados import equivalent


def run(job):
    (group, case, hpath, net, initial, pins), variant = job
    rec = json.loads((e4.OUT/"casos"/f"{case}-{variant}.json").read_text())
    faulty = [l.split() for l in net.splitlines()]
    opt = e4.optimize(faulty, variant)
    same = hashlib.sha256("".join(" ".join(g)+"\n" for g in opt).encode()).hexdigest() == rec["sha_red"]
    healthy = [l.split() for l in hpath.read_text().splitlines()]
    return dict(caso=case, variante=variant, misma_red=int(same), frente_al_mutante=equivalent(faulty, opt, 16),
                frente_al_sano=equivalent(healthy, opt, 16))


if __name__ == "__main__":
    jobs = [(c, v) for c in e4.cases() for v in "DR"]
    with ProcessPoolExecutor(8) as pool:
        rows = list(pool.map(run, jobs))
    with (e4.OUT/"equivalencia-mutante.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(len(rows), Counter((r["misma_red"], r["frente_al_mutante"], r["frente_al_sano"]) for r in rows))
