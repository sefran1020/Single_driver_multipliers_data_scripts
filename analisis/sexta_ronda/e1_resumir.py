"""Summarise E1 with the estimators fixed in datos/sexta-ronda/protocolo.md."""
import csv
import json
from collections import Counter
from pathlib import Path

OUT = Path(__file__).resolve().parents[2]/"datos"/"sexta-ronda"/"e1"


def flags(rec):
    sites = rec["rectificables"]
    solved = [s for s in sites if s["card"] is not None]
    row = dict(caso=rec["caso"], variante=rec["variante"], familia=rec["familia"], etapa=rec["etapa"], red=rec["red"],
               nodos=rec["nodos"], sitios_rect=len(sites), sitios_rect_internos=sum(not s["salida"] for s in sites),
               r=int(bool(sites)), tope=rec["tope"])
    for key in ("w4", "w8", "w16", "w4q", "w16q", "o4", "o8", "o16"):
        row[key] = int(any(s[key] for s in sites))
    row["e3"] = int(bool(solved))
    row["card"] = min((s["card"] for s in solved), default="")
    best = [s for s in solved if s["card"] == row["card"]]
    row["grado"] = min((s["grado"] for s in best), default="")
    row["brecha"] = int(row["e3"] and not row["w4"])
    # protocol reading: no minimal-cardinality site admits a restoration support
    row["nr"] = int(row["brecha"] and all(s["ninguna_restauracion"] for s in best))
    row["mixto"] = int(row["brecha"] and not row["nr"] and any(s["alguna_no_restauracion"] for s in best))
    row["sitio_salida"] = int(bool(best) and all(s["salida"] for s in best))
    return row


def main():
    rows = [flags(json.loads(p.read_text())) for p in sorted((OUT/"casos").glob("*.json"))]
    assert len(rows) == 480
    with (OUT/"resumen-por-caso.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    keys = ("r", "w4", "w8", "w16", "o4", "o16", "e3", "brecha", "nr", "mixto", "tope", "sitio_salida")
    table = []
    for variant in "NSDR":
        sub = [r for r in rows if r["variante"] == variant]
        table.append(dict(variante=variant, n=len(sub), **{k: sum(r[k] for r in sub) for k in keys},
                          card=dict(sorted(Counter(str(r["card"]) for r in sub).items())),
                          grado=dict(sorted(Counter(str(r["grado"]) for r in sub).items()))))
        print(table[-1])
        for fam in sorted({r["familia"] for r in sub}):
            part = [r for r in sub if r["familia"] == fam]
            print("   ", fam, {k: sum(r[k] for r in part) for k in ("r", "w4", "w16", "e3", "brecha", "nr")})
    (OUT/"resumen.json").write_text(json.dumps(table, indent=1)+"\n")


if __name__ == "__main__":
    main()
