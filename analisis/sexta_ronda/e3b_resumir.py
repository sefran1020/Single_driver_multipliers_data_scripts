"""Pre-declared analysis of E3b."""
import csv
import json
from collections import Counter
from math import comb
from pathlib import Path

OUT = Path(__file__).resolve().parents[2]/"datos"/"sexta-ronda"/"e3b"
OK = "verificado_por_referencia"


def sign(x, y):
    n, k = x+y, max(x, y)
    return 1.0 if n == 0 else min(1.0, 2*sum(comb(n, i) for i in range(k, n+1))/2**n)


rows = []
for p in sorted((OUT/"corridas").glob("*.json")):
    r = json.loads(p.read_text())
    s, e = r["selector"], r["enumeracion"]
    rows.append(dict(caso=r["case"], diseno=r["design"], familia=r["family"], primero=r["order"][0],
                     selector=int(s["outcome"] == OK), enumeracion=int(e["outcome"] == OK),
                     estado_selector=s["outcome"], estado_enumeracion=e["outcome"], s_selector=s["wall"], s_enumeracion=e["wall"],
                     propuestas_selector=s["proposals"], propuestas_enumeracion=e["proposals"], senales=s["señales"],
                     soporte_selector=len(s["trace"][-1].get("soporte", [])) if s["outcome"] == OK else ""))
assert len(rows) == 108
with (OUT/"pares.csv").open("w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
S = sum(r["selector"] for r in rows)
E = sum(r["enumeracion"] for r in rows)
only_s = sum(r["selector"] > r["enumeracion"] for r in rows)
only_e = sum(r["selector"] < r["enumeracion"] for r in rows)
per = Counter()
for r in rows:
    per[r["diseno"], "s"] += r["selector"]
    per[r["diseno"], "e"] += r["enumeracion"]
designs = sorted({r["diseno"] for r in rows})
ds = sum(per[d, "s"] > per[d, "e"] for d in designs)
de = sum(per[d, "s"] < per[d, "e"] for d in designs)
summary = dict(n=108, selector=S, enumeracion=E, solo_selector=only_s, solo_enumeracion=only_e, p_signos=sign(only_s, only_e),
               disenos_selector=ds, disenos_enumeracion=de, disenos_empate=len(designs)-ds-de, p_disenos=sign(ds, de),
               estados=dict(Counter((r["estado_selector"], r["estado_enumeracion"]) for r in rows).most_common()).__repr__(),
               familia={f: [sum(r["selector"] for r in rows if r["familia"] == f), sum(r["enumeracion"] for r in rows if r["familia"] == f)]
                        for f in ("stuck", "rewire")},
               primero={o: [sum(r["selector"] for r in rows if r["primero"] == o), sum(r["enumeracion"] for r in rows if r["primero"] == o)]
                        for o in ("selector", "enumeracion")},
               soporte=dict(Counter(str(r["soporte_selector"]) for r in rows)),
               senales=[min(r["senales"] for r in rows), max(r["senales"] for r in rows)],
               por_diseno={d: [per[d, "s"], per[d, "e"]] for d in designs})
(OUT/"resumen.json").write_text(json.dumps(summary, indent=1)+"\n")
print(json.dumps(summary, indent=1))
