"""Resume E1 v2 y lo contrasta con el registro histórico.

Produce, en datos/revision-integracion:
  e1-v2/resumen-por-caso.csv y e1-v2/resumen.json   mismos estimadores del protocolo, clasificación corregida
  e1-v2/cambios-clasificacion.csv                   sitios cuya clasificación cambió frente a e1/casos
No incorpora los testigos posteriores: eso lo hace posteriores.py en otra carpeta.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"analisis"/"sexta_ronda"))
from e1_resumir import flags  # reglas de agregación históricas, sin cambios

OLD = ROOT/"datos"/"sexta-ronda"/"e1"
OUT = ROOT/"datos"/"revision-integracion"/"e1-v2"
CLASS = ("restauracion", "alguna_no_restauracion", "ninguna_restauracion")
NEW = ("soporte_restauracion", "card_tope")
KEYS = ("r", "w4", "w8", "w16", "o4", "o16", "e3", "brecha", "nr", "mixto", "tope", "sitio_salida")


def write(path, rows):
    with path.open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def table(rows):
    out = []
    for variant in "NSDR":
        sub = [r for r in rows if r["variante"] == variant]
        gap = [r for r in sub if r["brecha"]]
        inner = [r for r in gap if not r["sitio_salida"]]
        out.append(dict(variante=variant, n=len(sub), **{k: sum(r[k] for r in sub) for k in KEYS},
                        brecha_interna=len(inner), nr_interna=sum(r["nr"] for r in inner),
                        nr_por_familia=dict(sorted(Counter(r["familia"] for r in gap if r["nr"]).items())),
                        brecha_por_familia=dict(sorted(Counter(r["familia"] for r in gap).items())),
                        card={str(k): v for k, v in sorted(Counter(str(r["card"]) for r in sub).items())},
                        grado={str(k): v for k, v in sorted(Counter(str(r["grado"]) for r in sub).items())}))
    return out


def main():
    rows, changes = [], []
    paths = sorted((OUT/"casos").glob("*.json"))
    assert [p.name for p in paths] == sorted(p.name for p in (OLD/"casos").glob("*.json")) and len(paths) == 480
    for path in paths:
        new, old = json.loads(path.read_text()), json.loads((OLD/"casos"/path.name).read_text())
        # Fuera de la clasificación, los 480 registros deben ser iguales campo por campo.
        strip = lambda rec: dict(rec, rectificables=[{k: v for k, v in s.items() if k not in CLASS+NEW}
                                                     for s in rec["rectificables"]])
        assert strip(new) == strip(old), path.name
        for a, b in zip(old["rectificables"], new["rectificables"]):
            if any(a.get(k) != b.get(k) for k in CLASS):
                changes.append(dict(caso=new["caso"], variante=new["variante"], sitio=a["sitio"],
                                    **{k+"_v1": a.get(k) for k in CLASS}, **{k+"_v2": b.get(k) for k in CLASS},
                                    soporte_restauracion=" ".join(b.get("soporte_restauracion") or [])))
        rows.append((flags(old), flags(new)))
    flipped = [(b["caso"], b["variante"]) for a, b in rows if a["nr"] != b["nr"]]
    assert flipped == [("filas_8_final_reconexion_04", "D"), ("filas_8_reduccion_reconexion_03", "D"),
                       ("filas_8_reduccion_reconexion_03", "R")], flipped
    same = [k for k in rows[0][0] if k not in ("nr", "mixto")]
    assert all(a[k] == b[k] for a, b in rows for k in same)
    fresh = [b for _, b in rows]
    result = table(fresh)
    write(OUT/"resumen-por-caso.csv", fresh)
    write(OUT/"cambios-clasificacion.csv", changes)
    (OUT/"resumen.json").write_text(json.dumps(result, indent=1, ensure_ascii=False)+"\n", encoding="utf8")
    got = {t["variante"]: (t["nr"], t["brecha"], t["nr_interna"], t["brecha_interna"]) for t in result}
    assert got["D"] == (12, 27, 10, 24) and got["R"] == (17, 28, 11, 22), got
    for t in result:
        print(t)
    print("sitios reclasificados", len(changes), "| defectos con NR cambiado", len(flipped))
    # Un tope a cardinalidad menor o igual que el mínimo del defecto dejaría abierta la clasificación.
    for path in paths:
        rec = json.loads(path.read_text())
        card = min((s["card"] for s in rec["rectificables"] if s["card"] is not None), default=None)
        for s in rec["rectificables"]:
            if s.get("incompleto"):
                print("tope", rec["caso"], rec["variante"], s["sitio"], "en cardinalidad", s["card_tope"],
                      "| mínimo del defecto", card, "| w4", int(any(t["w4"] for t in rec["rectificables"])))


if __name__ == "__main__":
    main()
