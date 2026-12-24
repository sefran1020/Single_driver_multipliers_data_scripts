"""Control: does ABC runeco finish on an optimized faulty netlist when given a long limit?"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e3_publico
import e3c_abc
import e4_publico_optimizado as e4

e3_publico.BUDGET = e3c_abc.BUDGET = int(sys.argv[2])
for job in e4.cases():
    group, case, hpath, net, initial, pins = job
    if case != sys.argv[1]:
        continue
    healthy = [l.split() for l in hpath.read_text().splitlines()]
    for variant in "D":
        rec = json.loads((e4.OUT/"casos"/f"{case}-{variant}.json").read_text())
        opt = e4.optimize([l.split() for l in net.splitlines()], variant)
        text = "".join(" ".join(g)+"\n" for g in opt)
        t = time.monotonic()
        r = e3c_abc.repair(case, healthy, text, rec["rectificables"])
        print(case, variant, r["outcome"], r["wall"], [(a["sitio"], a["respuesta"], a.get("soporte"), a.get("log"), a.get("codigo")) for a in r["attempts"]],
              "selector:", rec["selector"]["outcome"], rec["selector"].get("soporte"), flush=True)
