"""Frozen diagnostic arms. No checker or oracle labels enter the ranking procedure."""
import csv
from pathlib import Path
from comparacion_biblioteca import HERE,bank,campaign,control
from soporte_ampliado import supports

OUT=control.DATA/"controles-sitios"


def main():
    rows=bank()
    small=[r for r in rows if r["ancho"]=="8"]
    order=lambda i: ("guiada","fija") if i%2==0 else ("fija","guiada")
    jobs=[]
    for i,r in enumerate(small):
        _,_,win,_=control.build(r)
        retained=[l for l in win.decode().splitlines() if l.split()[0]!=r["punto"]]
        assert len(retained)==2
        jobs.append((r,order(i),("\n".join(retained)+"\n").encode()))
    campaign(jobs,OUT/"omitido")
    campaign([(r,order(i),b"") for i,r in enumerate(small)],OUT/"diagnostico",localizer=True)
    with (control.DATA/"resultados-campana/pares.csv").open() as f:
        cases={r["caso"] for r in csv.DictReader(f) if r["guiada"]==r["fija"]=="0" and r["red"].endswith("_16")}
    assert len(cases)==30
    for limit in (8,16):
        jobs=[]
        for i,r in enumerate(r for r in rows if r["caso"] in cases):
            _,net,win,_=control.build(r)
            gates=[l.split() for l in net.decode().splitlines()]
            windows=[]
            for l in win.decode().splitlines():
                site,*original=l.split()
                ranked=supports(gates,site,width=16)
                assert ranked[:4]==original
                windows.append(" ".join([site]+ranked[:limit]))
            jobs.append((r,order(i),("\n".join(windows)+"\n").encode()))
        campaign(jobs,OUT/("agotados16-s"+str(limit)),wide=True)


if __name__=="__main__":
    main()
