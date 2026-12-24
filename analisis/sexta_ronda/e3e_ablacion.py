"""E3e: selector without ranking (merge, constant drop and pruning only) on the 108 confirmatory defects."""
import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e3_publico

e3_publico.SELECTOR = HERE.parent/"piloto_selector"/"selector_ablacion.jl"
BASE = HERE.parents[1]/"datos"/"sexta-ronda"
OUT = BASE/"e3e"
OK = "verificado_por_referencia"


class Worker(e3_publico.Worker):
    def __init__(self):
        super().__init__()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"mutante.tsv").write_text("p0 BUF a0\np1 BUF zero\n")
            (root/"candidatos.tsv").write_text("p0 a0 b0\n")
            assert self.exchange(f"OPEN\t{root}\tpoda\t{root}\t1") == "READY"
            for a, b in ((1, 0), (1, 1), (0, 1)):
                assert self.exchange(f"{a}\t{b}").startswith("patch")


def run(path):
    c = json.loads(path.read_text())
    dest = OUT/"corridas"/(c["caso"]+".json")
    if dest.exists():
        return json.loads(dest.read_text())
    healthy = [l.split() for l in (BASE/"e3b"/"redes"/c["diseno"]/"sana.tsv").read_text().splitlines()]
    rec = dict(case=c["caso"])
    for budget in (20, 60):
        e3_publico.BUDGET = budget
        worker = Worker()
        try:
            r, _ = e3_publico.arm(worker, c["caso"], healthy, c["mutante"], c["sitios"], tuple(c["inicial"]), "poda")
        finally:
            worker.stop()
        last = r["trace"][-1]
        rec[f"s{budget}"] = dict(outcome=r["outcome"], wall=r["wall"], proposals=r["proposals"],
                                 sitio=last.get("sitio"), soporte=last.get("soporte"))
        if r["outcome"] == OK:
            break
    dest.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return rec


if __name__ == "__main__":
    (OUT/"corridas").mkdir(parents=True, exist_ok=True)
    paths = sorted((BASE/"e3b"/"casos").glob("*.json"))
    assert len(paths) == 108
    with ProcessPoolExecutor(6) as pool:
        for r in pool.map(run, paths):
            print(r["case"], r["s20"]["outcome"], r["s20"]["wall"], r.get("s60", {}).get("outcome"), flush=True)
