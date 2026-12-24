"""E4 follow-up: for public optimized defects without a confirmed rectifiable AND node, test the primary outputs."""
import csv
import json
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e4_publico_optimizado as e4
from e2_techo import ONE, W, lanes, miter, packed, run_net, step


def run(job):
    (group, case, hpath, net, initial, pins), variant = job
    rec = json.loads((e4.OUT/"casos"/f"{case}-{variant}.json").read_text())
    if rec["rectificables"]:
        return None
    healthy = [l.split() for l in hpath.read_text().splitlines()]
    opt = e4.optimize([l.split() for l in net.splitlines()], variant)
    pairs = lanes("e4/"+case)
    pairs[0] = initial
    base = packed(pairs)
    good = run_net(healthy, base, ONE)
    v = run_net(opt, base, ONE)
    wrong = [k for k in range(2*W) if v[f"p{k}"] != good[f"p{k}"]]
    state = "ninguna"
    if len(wrong) == 1:      # an output driver can only repair a defect that corrupts that single output
        name = f"p{wrong[0]}"
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/"m.blif").write_text(miter(healthy, opt, name))
            try:
                log = subprocess.run(["yosys-abc", "-c", e4.ABCSAT], cwd=tmp, capture_output=True, text=True, timeout=60).stdout
                state = "rectificable" if "UNSATISFIABLE" in log else "ninguna" if "SATISFIABLE" in log else "indeterminado"
            except subprocess.TimeoutExpired:
                state = "indeterminado"
    return dict(caso=case, variante=variant, salidas_erroneas_en_muestra=len(wrong), salida=state,
                supervivientes=rec["supervivientes"], indeterminados=rec["indeterminados"])


if __name__ == "__main__":
    jobs = [(c, v) for c in e4.cases() for v in "DR"]
    with ProcessPoolExecutor(8) as pool:
        rows = [r for r in pool.map(run, jobs) if r]
    with (e4.OUT/"salidas-primarias.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for k, n in sorted(Counter((r["variante"], r["salida"], "sin_sup" if r["supervivientes"] == 0 else "otros") for r in rows).items()):
        print(k, n)
    print(sorted(Counter(r["salidas_erroneas_en_muestra"] for r in rows).items())[:8])
