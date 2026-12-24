"""Resume E5 con los estimadores del protocolo (datos/revision-integracion/e5/protocolo.md).

Uso, desde la raíz: .venv/Scripts/python.exe -B -X utf8 analisis/revision_integracion/e5_resumir.py
"""
import csv
import hashlib
import json
from math import comb
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/"datos"/"revision-integracion"/"e5"
ARMS = ("selector", "poda", "enumeracion")


def signs(a, b):
    n, k = a+b, max(a, b)
    return min(1.0, 2*sum(comb(n, i) for i in range(k, n+1))/2**n) if n else 1.0


def main():
    seal = json.loads((OUT/"cierre-previo.json").read_text(encoding="utf8"))
    for name, digest in seal["sha256"].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == digest, name
    runs = [json.loads(p.read_text(encoding="utf8")) for p in sorted((OUT/"corridas").glob("*.json"))]
    assert sorted([r["caso"], r["variante"]] for r in runs) == sorted(seal["casos"])
    with (OUT/"acceso.csv").open(encoding="utf8", newline="") as f:
        reach = {(r["caso"], r["variante"]): r for r in csv.DictReader(f)}
    rows = []
    for r in runs:
        row = {k: r[k] for k in ("caso", "variante", "origen", "sitio", "card", "n_senales", "n_posteriores")}
        row.update(card_anterior=reach[r["caso"], r["variante"]]["card_anterior"], tope_anterior=reach[r["caso"], r["variante"]]["tope"])
        for m in ARMS:
            b = r["brazos"][m]
            last = b.get("60", b["20"])
            row.update({f"{m}_20": int(b["20"]["resultado"] == "verificado"), f"{m}_60": int(last["resultado"] == "verificado"),
                        f"{m}_s": last["segundos"], f"{m}_propuestas": last["propuestas"], f"{m}_soporte": len(last["soporte"]) if "soporte" in last else "",
                        f"{m}_restauracion": last.get("restauracion", ""), f"{m}_posterior": last.get("usa_posterior", "")})
        rows.append(row)
    with (OUT/"resumen-por-caso.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    result = {}
    for v in "DR":
        sub = [r for r in rows if r["variante"] == v]
        s = dict(n=len(sub), lote=sum(r["origen"] == "lote" for r in sub), senales=[min(r["n_senales"] for r in sub), max(r["n_senales"] for r in sub)])
        for m in ARMS:
            hit = [r for r in sub if r[f"{m}_20"]]
            any60 = [r for r in sub if r[f"{m}_60"]]
            s[m] = dict(v20=len(hit), v60=len(any60), v20_lote=sum(r["origen"] == "lote" for r in hit),
                        por_card={c: [sum(r[f"{m}_20"] for r in sub if r["card"] == c), sum(r[f"{m}_60"] for r in sub if r["card"] == c),
                                      sum(r["card"] == c for r in sub)] for c in (1, 2, 3)},
                        mediana_s=median(r[f"{m}_s"] for r in hit), maximo_s=max(r[f"{m}_s"] for r in hit),
                        soporte_mayor_que_minimo=sum(r[f"{m}_soporte"] > r["card"] for r in any60),
                        restauracion=sum(r[f"{m}_restauracion"] for r in any60), usa_posterior=sum(r[f"{m}_posterior"] for r in any60))
        for m in ("enumeracion", "poda"):
            for b in (20, 60):
                a = sum(r[f"selector_{b}"] > r[f"{m}_{b}"] for r in sub)
                c = sum(r[f"selector_{b}"] < r[f"{m}_{b}"] for r in sub)
                s[f"selector_vs_{m}_{b}"] = dict(solo_selector=a, solo_otro=c, p=signs(a, c))
        s["acceso"] = dict(con_reparacion_anterior=sum(r["card_anterior"] != "" for r in sub),
                           mismo_minimo=sum(str(r["card_anterior"]) == str(r["card"]) for r in sub),
                           sin_reparacion=sum(r["card_anterior"] == "" and str(r["tope_anterior"]) == "0" for r in sub),
                           indeterminado=sum(r["card_anterior"] == "" and str(r["tope_anterior"]) == "1" for r in sub))
        result[v] = s
    p = [result[v]["selector_vs_enumeracion_20"] for v in "DR"]
    frac = [result[v]["selector"]["v20"]/result[v]["n"] for v in "DR"]
    result["decision"] = dict(ventaja_afirmada=all(x["p"] < .05 and x["solo_selector"] > x["solo_otro"] for x in p),
                              lectura="limite en la ventana" if min(frac) >= .9 else "limite en la busqueda" if min(frac) < .5 else "sin calificativo")
    (OUT/"resumen.json").write_text(json.dumps(result, indent=1)+"\n", encoding="utf8", newline="\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
