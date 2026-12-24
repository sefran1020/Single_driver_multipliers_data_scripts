"""Summarize the new paired cohorts from the supplement using only Python's stdlib."""
import csv
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean,median

DATA=Path(__file__).resolve().parents[1]/"datos"


def records(relative):
    with (DATA/relative).open() as f:
        return list(csv.DictReader(f))


def summary():
    main={r["caso"]:r for r in records("resultados-campana/corridas.csv") if r["politica"]=="guiada"}
    for arm,n in (("comparacion-biblioteca",480),("controles-sitios/omitido",240),
                  ("controles-sitios/diagnostico",240),("controles-sitios/agotados16-s8",60),
                  ("controles-sitios/agotados16-s16",60)):
        rows=records(arm+"/corridas.csv")
        assert len(rows)==len({(r["caso"],r["politica"]) for r in rows})==n
        for policy in sorted({r["politica"] for r in rows}):
            group=[r for r in rows if r["politica"]==policy]
            print(arm,policy,Counter(r["estado"] for r in group),
                  {k:sum(int(r[k]) for r in group if r[k]) for k in ("visitas","propuestas","rondas","soporte","terminos")})
            if arm.endswith("diagnostico"):
                print("altered-site rank and outcome",Counter((r["rango_alterado"],r["estado"]) for r in group))
    replay=records("comparacion-biblioteca/replay-local.csv")
    assert len(replay)==7200
    print("Four-signal warmed batch seconds",{
        p:sum(int(r["local_ns"]) for r in replay if r["politica"]==p)/30e9 for p in ("guiada","fija")})
    service=records("comparacion-biblioteca/procesos.csv")
    assert len(service)==64
    groups=defaultdict(list)
    for r in service:
        groups[r["modo"],r["politica"],r["caso"]].append(r)
    for mode in ("nuevo","persistente"):
        for p in ("guiada","fija"):
            values=[g for (m,k,c),g in groups.items() if (m,k)==(mode,p)]
            assert len(values)==8 and all(len(g)==2 for g in values)
            print("service",mode,p,{k:median(mean(float(r[k]) for r in g) for g in values)
                                   for k in ("pared_s","inicializacion_s","local_s","compilacion_anidada_s","comprobacion_s")})
        cases=sorted({c for m,k,c in groups if m==mode})
        print("service median paired guided minus fixed",mode,
              median(mean(float(r["pared_s"]) for r in groups[mode,"guiada",c])-
                     mean(float(r["pared_s"]) for r in groups[mode,"fija",c]) for c in cases))
    eco=records("abc-eco-divisores/corridas.csv")
    assert len(eco)==294
    for div in ("cuatro","anteriores"):
        for bits in ("8","16"):
            group=[r for r in eco if r["divisores"]==div and r["caso"].split("_")[1]==bits]
            print("ABC",div,bits,Counter(r["estado"] for r in group),
                  Counter((main[r["caso"]]["estado"]=="certificado",r["estado"]=="equivalente") for r in group))
    public=records("redes-publicas/corridas.csv")
    print("Public designs",Counter((r["politica"],r["estado"]) for r in public))
    assert len(public)==24
    abc_public=records("redes-publicas/abc/corridas.csv")
    assert len(abc_public)==12
    print("ABC public designs",Counter(r["estado"] for r in abc_public))


if __name__=="__main__":
    summary()
