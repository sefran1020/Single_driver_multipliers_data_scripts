"""Run the prespecified two-policy transfer panel on eligible public netlists."""
import csv
import hashlib
import json
import os
import tarfile
import tempfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

from comparacion_biblioteca import prepare,control
from oraculo_8b import simulate
from redes_publicas import DESIGNS,DEST
from replay_proposals import inputs_and_product,patterns


def digest(value):
    return hashlib.sha256(value.encode()).digest()


def encode(lines):
    return "".join(" ".join(line)+"\n" for line in lines).encode()


def mutations(design,gates):
    ands=[i for i,g in enumerate(gates) if g[1]=="AND"]
    pairs=patterns(16)
    inputs,product=inputs_and_product(pairs,16)
    for family in ("stuck","rewire"):
        middle=range(len(ands)//4,3*len(ands)//4)
        key=lambda j:digest(f"public-transfer-1/{design}/{family}/{gates[ands[j]][0]}")
        confirmed=0
        for j in sorted(middle,key=key):
            i=ands[j]
            site,op,x,y=gates[i]
            if family=="stuck":
                replacement=[site,"BUF","zero"]
            else:
                pool=[gates[k][0] for k in ands[:j-63] if gates[k][0] not in (x,y)]
                other=min(pool,key=lambda n:digest(f"public-pin-1/{design}/{site}/{n}"))
                replacement=[site,op,x,other]
            faulty=gates[:i]+[replacement]+gates[i+1:]
            result=simulate(faulty,inputs,None,0)
            wrong=0
            for k,col in enumerate(product):
                wrong |= result[f"p{k}"]^col
            row=dict(diseno=design,familia=family,sitio=site,original=" ".join(gates[i]),
                     mutacion=" ".join(replacement),detectado=int(bool(wrong)))
            if not wrong:
                yield row,None
                continue
            case=f"{design}-{family}-{confirmed+1}"
            lane=(wrong&-wrong).bit_length()-1
            a,b=pairs[lane]
            actual=sum(((result[f"p{k}"]>>lane)&1)<<k for k in range(32))
            initial=dict(propuesta=0,a=a,b=b,salida=actual,producto=a*b)
            windows=[]
            for k in ands[j-1:j+2]:
                ranked=list(sorted(faulty[k][2:]))
                for n,_,*pins in reversed(faulty[:k]):
                    ranked.extend(sorted(pins)+[n])
                    if len(set(ranked)-{"zero","one"})>=4:
                        break
                signals=list(dict.fromkeys(n for n in ranked if n not in ("zero","one")))[:4]
                assert len(signals)==4
                windows.append([faulty[k][0]]+signals)
            yield dict(**row,caso=case),(case,encode(faulty),encode(windows),initial)
            confirmed+=1
            if confirmed==3:
                break
        assert confirmed==3


def run_pair(args):
    i,source,healthy,job=args
    os.sched_setaffinity(0,{2*(i%6)})
    control.HERE=source
    case,net,windows,witness=job
    archive=healthy.parent/(case+".tar.gz")
    with tempfile.TemporaryDirectory() as tmp:
        if not archive.exists():
            work=Path(tmp)/case
            control.stage(work,net,windows,witness)
            policies=("guiada","completa") if i%2==0 else ("completa","guiada")
            for p in policies:
                r=control.supervise(work,p,healthy,16)
                assert r["estado"] in ("certificado","busqueda_agotada","tiempo_agotado","memoria_agotada"),r
            part=archive.with_suffix(".part")
            with tarfile.open(part,"w:gz",compresslevel=1) as tar:
                tar.add(work,arcname=case)
            part.replace(archive)
    with tarfile.open(archive) as tar:
        return [json.load(tar.extractfile(f"{case}/{p}.json")) for p in ("guiada","completa")]


def main():
    records=[]
    jobs=[]
    with tempfile.TemporaryDirectory() as temp:
        source=prepare(Path(temp))
        for design in DESIGNS:
            root=DEST/design
            original=json.loads((root/"resultado.json").read_text())["veredicto"]["estado"]
            log=root/"revsca.log"
            if original!="certificado" and not (log.exists() and "The multiplier is correct!" in log.read_text().splitlines()):
                continue
            healthy=root/"sana.tsv"
            gates=[s.split() for s in healthy.read_text().splitlines()]
            for row,job in mutations(design,gates):
                records.append(row)
                if job is not None:
                    jobs.append((len(jobs),source,healthy,job))
        with ProcessPoolExecutor(max_workers=6) as pool:
            outcomes=[r for block in pool.map(run_pair,jobs) for r in block]
    for name,rows in (("extracciones",records),("corridas",outcomes)):
        if rows:
            with (DEST/(name+".csv")).open("w",newline="") as f:
                writer=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
                writer.writeheader()
                writer.writerows(rows)
    print("Public panel:",len(outcomes),"runs.")


if __name__=="__main__":
    main()
