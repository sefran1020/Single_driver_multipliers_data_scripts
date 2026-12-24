"""Posición del nodo alterado en la lista suministrada y nodo alcanzado en los fallos a 20 s.

Solo lee registros archivados de los 108 defectos confirmatorios (e3b y e3c); no ejecuta reparadores.
Un fallo del selector o de la enumeración cuenta como «sin propuesta en el alterado» si ninguna propuesta
registrada está en ese nodo. En ABC se cuenta el nodo cuya llamada a runeco no terminó dentro del plazo.
Salida: datos/revision-integracion/por-diseno/posicion-nodo.json.
Uso, desde la raíz: .venv/Scripts/python.exe -B -X utf8 analisis/revision_integracion/posicion_nodo.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
B = ROOT/"datos"/"sexta-ronda"
OK = "verificado_por_referencia"


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def main():
    cases = [load(p) for p in sorted((B/"e3b"/"casos").glob("*.json"))]
    assert len(cases) == 108
    out = dict(defectos=108, posicion_alterado={}, nodos_en_orden_de_red=0)
    arms = {m: dict(verificados=0, fallos=0, fallos_sin_propuesta_en_alterado=0) for m in ("selector", "enumeracion")}
    abc = dict(verificados=0, fallos=0, fallos_en_primer_nodo=0, fallos_en_alterado=0)
    for c in cases:
        sites, point = c["sitios"], c["punto"]
        pos = str(sites.index(point)+1)
        out["posicion_alterado"][pos] = out["posicion_alterado"].get(pos, 0)+1
        names = [g.split()[0] for g in c["mutante"].splitlines()]
        where = [names.index(s) for s in sites]
        out["nodos_en_orden_de_red"] += where == sorted(where)
        run = load(B/"e3b"/"corridas"/(c["caso"]+".json"))
        for m, a in arms.items():
            if run[m]["outcome"] == OK:
                a["verificados"] += 1
            else:
                a["fallos"] += 1
                a["fallos_sin_propuesta_en_alterado"] += all(t.get("sitio") != point for t in run[m]["trace"])
        r = load(B/"e3c"/"corridas"/(c["caso"]+".json"))
        if r["outcome"] == OK:
            abc["verificados"] += 1
        else:
            # Cada intento registrado es una llamada terminada: el plazo venció en el nodo siguiente.
            assert r["outcome"] == "tiempo_agotado" and [a["sitio"] for a in r["attempts"]] == sites[:len(r["attempts"])]
            abc["fallos"] += 1
            abc["fallos_en_primer_nodo"] += len(r["attempts"]) == 0
            abc["fallos_en_alterado"] += sites[len(r["attempts"])] == point
    out.update(arms, abc=abc)
    (ROOT/"datos"/"revision-integracion"/"por-diseno"/"posicion-nodo.json").write_text(
        json.dumps(out, indent=1)+"\n", encoding="utf8", newline="\n")
    print(json.dumps(out))


if __name__ == "__main__":
    main()
