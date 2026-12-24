"""Audit live runs against their archived traces, checked proofs and eight-bit reference."""
import csv
import hashlib
import json
import tarfile
from collections import Counter
from itertools import combinations
from pathlib import Path

from oraculo_8b import simulate, truth_column

DATA=Path(__file__).resolve().parents[1]/"datos"


def write_rows(path,rows):
    with path.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def inspect(root, expected, mode):
    bank={r["caso"]:r for r in csv.DictReader((DATA/"campana-principal/manifiesto.csv").open())}
    refs={r["caso"]:r for r in csv.DictReader((DATA/"oraculo-8b.csv").open())}
    inputs={"zero":0,"one":(1<<65536)-1}
    for k in range(8):
        for side,shift in (("a",8),("b",0)):
            inputs[f"{side}{k}"]=truth_column((i>>(shift+k))&1 for i in range(65536))
    target=[truth_column(((i>>8)*(i&255)>>k)&1 for i in range(65536)) for k in range(16)]
    rows=[]
    checked=set()
    for src in sorted(root.glob("*.tar.gz")):
        case=src.name[:-7]
        with tarfile.open(src) as t:
            def read(name):
                return t.extractfile(case+"/"+name).read()
            members=set(t.getnames())
            policies=[p for p in ("guiada","fija","completa","minima") if case+"/"+p+".json" in members]
            windows={a[0]:a[1:] for a in (l.split() for l in read("candidatos.tsv").decode().splitlines())}
            for p in policies:
                localization={}
                if mode=="diagnostico":
                    localization=json.loads(read(p+"-localizacion.json"))
                    assert list(windows)==[line.split()[0] for line in localization["ventanas"]]
                altered=bank[case]["punto"]
                rank=list(windows).index(altered)+1 if altered in windows else 0
                r=json.loads(read(p+".json"))
                assert r["estado"] in ("certificado","busqueda_agotada","tiempo_agotado","memoria_agotada")
                tracepath=p+"/traza.tsv"
                trace=list(csv.DictReader(read(tracepath).decode().splitlines(),delimiter="\t")) if case+"/"+tracepath in members else []
                emitted=[v for v in trace if v["diagnostico"]=="propuesta"]
                finished=r["estado"] in ("certificado","busqueda_agotada")
                effective=terms_used=""
                if finished:
                    detail=json.loads(read(p+"/resultado_interno.json"))
                    assert len(emitted)==detail["propuestas"]
                if r["estado"]=="certificado":
                    j=len(emitted)
                    verdict=json.loads(read(p+f"/veredicto_{j}.json"))
                    patch=read(p+f"/propuesta_{j}.tsv")
                    digest=hashlib.sha256(patch).hexdigest()
                    assert digest==r["parche_sha256"]==verdict["sha256"] and verdict["motor"]=="AMulet2+Pacheck2" and verdict["estado"]=="certificado"
                    if case in refs and digest not in checked:
                        wires=simulate([line.split() for line in patch.decode().splitlines()],inputs,None,0)
                        assert all(wires[f"p{k}"]==col for k,col in enumerate(target))
                        checked.add(digest)
                    last=emitted[-1]
                    signals=windows[last["punto"]]
                    coeff=int(last["accion"])
                    terms=[()]+[(i,) for i in range(len(signals))]+list(combinations(range(len(signals)),2))
                    used=[term for i,term in enumerate(terms) if coeff>>i & 1]
                    effective=len(set(k for term in used for k in term))
                    terms_used=len(used)
                    if mode in ("original","omitido"):
                        assert refs[case]["supplied_quadratic" if mode=="original" else "omitted_quadratic"]=="1"
                if mode in ("original","omitido"):
                    feasible=refs[case]["supplied_quadratic" if mode=="original" else "omitted_quadratic"]=="1"
                    assert (r["estado"]=="certificado")==feasible
                rows.append(dict(caso=case,politica=p,estado=r["estado"],segundos=r["segundos"],
                                 sitios=" ".join(windows),rango_alterado=rank,sitio_reparado=emitted[-1]["punto"] if r["estado"]=="certificado" else "",
                                 localizacion_s=localization.get("segundos",""),
                                 visitas=len(trace) if finished else "",rondas=detail["ejemplos"] if finished else "",
                                 propuestas=len(emitted) if finished else "",soporte=effective,terminos=terms_used,
                                 parche=r["parche_sha256"]))
    assert len(rows)==expected,(len(rows),expected)
    write_rows(root/"corridas.csv",rows)
    for p in sorted({r["politica"] for r in rows}):
        group=[r for r in rows if r["politica"]==p]
        complete=[r for r in group if r["visitas"]!=""]
        cert=[r for r in group if r["estado"]=="certificado"]
        print(root.name,p,Counter(r["estado"] for r in group),
              [sum(r[k] for r in complete) for k in ("visitas","rondas","propuestas")],round(sum(r["segundos"] for r in group),2),
              [sum(r[k] for r in cert) for k in ("soporte","terminos")],flush=True)
    return rows


if __name__=="__main__":
    inspect(DATA/"comparacion-biblioteca",480,"original")
    for folder,number in (("omitido",240),("diagnostico",240),("agotados16-s8",60),("agotados16-s16",60)):
        directory=DATA/"controles-sitios"/folder
        if len(list(directory.glob("*.tar.gz")))*2==number:
            inspect(directory,number,folder)
