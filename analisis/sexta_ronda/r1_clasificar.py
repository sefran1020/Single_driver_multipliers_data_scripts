"""Cheap reanalyses asked by the pre-submission review: restoration class of public patches, Table 5 split,
degree on three-signal supports, window rules on N, cumulative-time data."""
import csv
import glob
import json
from collections import Counter
from pathlib import Path

B = Path(__file__).resolve().parents[2]/"datos"/"sexta-ronda"
OK = "verificado_por_referencia"


def base(w):
    return "n"+w[3:] if w.startswith("inv") else w


orig = {}
for f in (B/"e3b"/"extracciones.csv", B.parent/"redes-publicas"/"extracciones.csv"):
    for r in csv.DictReader(open(f, encoding="utf-8-sig")):
        if r.get("caso"):
            orig[r["caso"]] = (r["sitio"], {base(w) for w in r["original"].split()[2:]})

out = Counter()
rows = []
for grp, pat in (("confirmatorio", "e3b"), ("exploratorio", "e3")):
    for f in sorted(glob.glob(str(B/pat/"corridas"/"*.json"))):
        r = json.load(open(f, encoding="utf8"))
        site, pins = orig[r["case"]]
        last = r["selector"]["trace"][-1]
        if r["selector"]["outcome"] == OK:
            kind = "restauracion" if last["sitio"] == site and {base(w) for w in last["soporte"]} == pins else \
                   ("mismo_nodo_otras_senales" if last["sitio"] == site else "otro_nodo")
            out[grp, "selector", kind] += 1
            rows.append(dict(caso=r["case"], grupo=grp, metodo="selector", clase=kind, sitio=last["sitio"], soporte=" ".join(last["soporte"])))
        a = json.load(open(B/"e3c"/"corridas"/(r["case"]+".json"), encoding="utf8"))
        if a["outcome"] == OK:
            last = a["attempts"][-1]
            kind = "restauracion" if last["sitio"] == site and {base(w) for w in last["soporte"]} == pins else \
                   ("mismo_nodo_otras_senales" if last["sitio"] == site else "otro_nodo")
            out[grp, "abc", kind] += 1
            rows.append(dict(caso=r["case"], grupo=grp, metodo="abc", clase=kind, sitio=last["sitio"], soporte=" ".join(last["soporte"])))
for k, v in sorted(out.items()):
    print(k, v)
with open(B/"r1-clases-parches-publicos.csv", "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

# Table 5 split: altered node vs distractors
t = Counter()
for f in glob.glob(str(B/"e2"/"casos"/"*.json")):
    r = json.load(open(f, encoding="utf8"))
    for s in r["sitios"]:
        t[r["grupo"], "alterado" if s["sitio"] == r["punto"] else "distractor", s["estado"]] += 1
for k, v in sorted(t.items()):
    print("E2", k, v)

# degree where three signals are needed, and window rules on N
for v in "NSDR":
    deg = Counter()
    o4 = w4 = 0
    for f in glob.glob(str(B/"e1"/"casos"/f"*-{v}.json")):
        r = json.load(open(f, encoding="utf8"))
        solved = [s for s in r["rectificables"] if s["card"] is not None]
        o4 += any(s["o4"] for s in r["rectificables"])
        w4 += any(s["w4"] for s in r["rectificables"])
        if solved:
            c = min(s["card"] for s in solved)
            if c == 3:
                deg[min(s["grado"] for s in solved if s["card"] == 3)] += 1
    sites = [len(json.load(open(f, encoding="utf8"))["rectificables"]) for f in glob.glob(str(B/"e1"/"casos"/f"*-{v}.json"))]
    print("E1", v, "grado en soportes de 3:", dict(deg), "w4 distancia", w4, "o4 orden", o4, "mediana sitios rect", sorted(sites)[60])

# cumulative verification times at up to 60 s (20 s run, else the 60 s rerun)
cum = {m: [] for m in ("selector", "enumeracion", "abc")}
for f in glob.glob(str(B/"e3d"/"corridas"/"*.json")):
    d = json.load(open(f, encoding="utf8"))
    b = json.load(open(B/"e3b"/"corridas"/(d["case"]+".json"), encoding="utf8"))
    a = json.load(open(B/"e3c"/"corridas"/(d["case"]+".json"), encoding="utf8"))
    first = dict(selector=b["selector"], enumeracion=b["enumeracion"], abc=a)
    for m in cum:
        if first[m]["outcome"] == OK:
            cum[m].append(first[m]["wall"])
        elif d["at60"][m]["outcome"] == OK:
            cum[m].append(max(20.0, d["at60"][m]["wall"]))
json.dump({m: sorted(v) for m, v in cum.items()}, open(B/"r1-tiempos-acumulados.json", "w"))
for m, v in cum.items():
    v = sorted(v)
    print("cum", m, {t_: sum(x <= t_ for x in v) for t_ in (1, 2, 5, 10, 20, 40, 60)})
