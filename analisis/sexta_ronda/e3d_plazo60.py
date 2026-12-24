"""E3d: budget sensitivity at 60 s for selector, enumeration and ABC on the 108 confirmatory defects."""
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e3_publico
import e3c_abc

e3_publico.BUDGET = e3c_abc.BUDGET = 60
BASE = HERE.parents[1]/"datos"/"sexta-ronda"
OUT = BASE/"e3d"
OK = "verificado_por_referencia"


def run(path):
    c = json.loads(path.read_text())
    case = c["caso"]
    dest = OUT/"corridas"/(case+".json")
    if dest.exists():
        return json.loads(dest.read_text())
    before = json.loads((BASE/"e3b"/"corridas"/(case+".json")).read_text())
    abc20 = json.loads((BASE/"e3c"/"corridas"/(case+".json")).read_text())
    at20 = dict(selector=before["selector"]["outcome"], enumeracion=before["enumeracion"]["outcome"], abc=abc20["outcome"])
    healthy = [l.split() for l in (BASE/"e3b"/"redes"/c["diseno"]/"sana.tsv").read_text().splitlines()]
    order = sorted(at20, key=lambda m: hashlib.sha256(f"e3d/{case}/{m}".encode()).digest())
    rec = dict(case=case, order=order, at20=at20, at60={})
    for method in order:
        if at20[method] == OK:
            rec["at60"][method] = dict(outcome=OK, heredado=1)
        elif method == "abc":
            r = e3c_abc.repair(case, healthy, c["mutante"], c["sitios"])
            rec["at60"][method] = dict(outcome=r["outcome"], wall=r["wall"], attempts=r["attempts"])
        else:
            worker = e3_publico.Worker()
            try:
                r, _ = e3_publico.arm(worker, case, healthy, c["mutante"], c["sitios"], tuple(c["inicial"]), method)
            finally:
                worker.stop()
            rec["at60"][method] = dict(outcome=r["outcome"], wall=r["wall"], proposals=r["proposals"])
    dest.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return rec


if __name__ == "__main__":
    (OUT/"corridas").mkdir(parents=True, exist_ok=True)
    paths = sorted((BASE/"e3b"/"casos").glob("*.json"))
    assert len(paths) == 108
    with ProcessPoolExecutor(6) as pool:
        for r in pool.map(run, paths):
            print(r["case"], {m: (v["outcome"], v.get("wall")) for m, v in r["at60"].items()}, flush=True)
