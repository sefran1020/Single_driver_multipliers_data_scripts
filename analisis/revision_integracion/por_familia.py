"""Límite de la reparación por familia de fallo, a ocho y a dieciséis bits. Desglose posterior y descriptivo.

Solo lee registros archivados. Salida: datos/revision-integracion/por-familia.json.
Uso, desde la raíz: .venv/Scripts/python.exe -B -X utf8 analisis/revision_integracion/por_familia.py
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REV, E4 = ROOT/"datos"/"revision-integracion", ROOT/"datos"/"sexta-ronda"/"e4"
FAMILIES = ("atasco", "inversion", "reconexion", "sustitucion")


def table(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    out = {}
    for name, path in (("lote", "e1-v2"), ("con_posteriores", "testigos-2026-12-22")):
        rows = table(REV/path/"resumen-por-caso.csv")
        out[name] = {}
        for v in "DR":
            part = {f: dict(n=0, sin_nodo=0, brecha=0) for f in FAMILIES}
            for r in rows:
                if r["variante"] == v:
                    c = part[next(f for f in FAMILIES if f in r["caso"])]
                    c["n"] += 1
                    c["sin_nodo"] += r["r"] == "0"
                    c["brecha"] += r["brecha"] == "1"
            total = lambda fs: {k: sum(part[f][k] for f in fs) for k in ("n", "sin_nodo", "brecha")}
            out[name][v] = dict(part, total=total(FAMILIES), sin_atasco=total(FAMILIES[1:]))
    outputs = {(r["caso"], r["variante"]): r for r in table(E4/"salidas-primarias.csv")}
    out["publicos_16"] = {}
    for v in "DR":
        part = {f: dict(n=0, nodo_AND=0, solo_salida=0, sin_nodo=0, sin_clasificar=0) for f in ("stuck", "rewire")}
        for p in sorted((E4/"casos").glob(f"*-{v}.json")):
            r = json.loads(p.read_text(encoding="utf8"))
            c = part["stuck" if "-stuck-" in r["caso"] else "rewire"]
            c["n"] += 1
            if r["rectificables"]:
                c["nodo_AND"] += 1
            elif outputs[r["caso"], v]["salida"] == "rectificable":
                c["solo_salida"] += 1
            elif r["indeterminados"] or r["supervivientes"] > 12 or outputs[r["caso"], v]["salida"] != "ninguna":
                c["sin_clasificar"] += 1
            else:
                c["sin_nodo"] += 1
        out["publicos_16"][v] = part
    assert [sum(out["publicos_16"][v][f]["sin_nodo"] for f in ("stuck", "rewire")) for v in "DR"] == [20, 27]
    assert [sum(out["publicos_16"][v][f]["sin_clasificar"] for f in ("stuck", "rewire")) for v in "DR"] == [5, 6]
    (REV/"por-familia.json").write_text(json.dumps(out, indent=1)+"\n", encoding="utf8", newline="\n")
    print(json.dumps(out))


if __name__ == "__main__":
    main()
