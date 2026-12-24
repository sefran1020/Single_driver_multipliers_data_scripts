"""Construye el banco previo a la comparación, sin invocar los reparadores."""
import argparse
import csv
import hashlib
import json
import random
import shutil
import sys
import time
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DATA = PROJECT/"datos"
sys.path.insert(0,str(HERE.parent/"piloto_16b"))
from redes import generate
from formal import Oracle, formal, sha
sys.path.insert(0,str(HERE.parent/"piloto_ampliado"))
from ampliar import candidates, FAMILIES

SEED = 20261206
QUOTA, MAX_DRAW = 5,8
STAGES = ("producto","reduccion","final")
POLICIES = ("fija","guiada","pares","soporte_fijo")


def csvrows(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def savecsv(path,rows):
    with path.open("w",newline="",encoding="utf-8") as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def save(path,obj):
    path.write_bytes((json.dumps(obj,indent=2,ensure_ascii=False)+"\n").encode())


def encoded(gates):
    return ("\r\n".join(" ".join(g) for g in gates)+"\r\n").encode("ascii")


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def prior():
    sites=defaultdict(set)
    hashes=set()
    def record(w,arch,name,digest,net):
        assert sha(net)==digest
        hashes.add(digest)
        sites[w,arch].add(name)
    for bank in ("piloto-8b","piloto-ampliado-8b"):
        base=DATA/bank
        for c in csvrows(base/"manifiesto.csv"):
            record(8,c["caso"].split("_")[0],c["punto_inyectado"],c["mutante_sha256"],
                   base/c["caso"]/"mutante.tsv")
    base=DATA/"piloto-cegis-16b"
    for c in json.loads((base/"manifiesto.json").read_text()):
        record(16,c["arquitectura"],c["original"][0],c["sha_mutante"],base/c["caso"]/"mutante.tsv")
    for p in (base/"reserva").glob("*/manifiesto.json"):
        c=json.loads(p.read_text())
        record(16,"filas",c["original"][0],c["sha_mutante"],p.parent/"mutante.tsv")
    return sites,hashes


@cache
def patterns(width):
    if width==8:
        pairs=[divmod(i,256) for i in range(65536)]
    else:
        rng=random.Random(SEED+16)
        special=[0,65535,*[1<<k for k in range(16)]]
        pairs=[(a,b) for a in special for b in special]
        pairs.extend((rng.randrange(65536),rng.randrange(65536)) for _ in range(2048))
    def pack(values,k):
        data=bytearray((len(values)+7)//8)
        for j,v in enumerate(values):
            data[j//8] |= ((v>>k)&1)<<(j%8)
        return int.from_bytes(data,"little")
    mask=(1<<len(pairs))-1
    inputs={"zero":0,"one":mask}
    for p,values in zip(("a","b"),zip(*pairs)):
        for k in range(width):
            inputs[f"{p}{k}"]=pack(values,k)
    expected=[pack([a*b for a,b in pairs],k) for k in range(2*width)]
    return pairs,inputs,expected


def outputs(gates,v,width):
    v=v.copy()
    for name,op,*pins in gates:
        x,y=v[pins[0]],v[pins[-1]]
        if op=="AND": v[name]=x&y
        elif op=="OR": v[name]=x|y
        elif op=="XOR": v[name]=x^y
        elif op=="BUF": v[name]=x
        elif op=="NOT": v[name]=x^v["one"]
        else: raise ValueError(op)
    return [v[f"p{k}"] for k in range(2*width)]


def scalar(gates,width,a,b):
    v={f"{p}{k}":(x>>k)&1 for p,x in (("a",a),("b",b)) for k in range(width)}
    return sum(x<<k for k,x in enumerate(outputs(gates,dict(v,zero=0,one=1),width)))


def confirm(gates,width,oracle,path,case):
    pairs,inputs,expected=patterns(width)
    diff=0
    for value,reference in zip(outputs(gates,inputs,width),expected,strict=True):
        diff |= value^reference
    if diff:
        a,b=pairs[(diff & -diff).bit_length()-1]
        method="enumeracion" if width==8 else "vectores_prefijados"
    elif width==8:
        return "equivalente","enumeracion",None
    else:
        symbolic=oracle.witness(gates)
        if symbolic is None:
            work=path/"controles"/case
            work.mkdir(parents=True)
            net=work/"mutante.tsv"
            net.write_bytes(encoded(gates))
            verdict=formal(net,work/"prueba",time.monotonic()+60)
            save(work/"veredicto.json",verdict)
            if verdict["estado"]!="contraejemplo":
                result="equivalente" if verdict["estado"]=="certificado" else "indeterminado"
                return result,"PAC",None
            symbolic=verdict
        a,b=symbolic["a"],symbolic["b"]
        method=symbolic["motor"]
    actual=scalar(gates,width,a,b)
    assert actual!=a*b
    return "confirmado",method,(a,b,actual,a*b)


def inject(gates,index,family,width,rng):
    name,op,x,y=gates[index]
    if family=="reconexion":
        pool=[gate[0] for gate in gates[max(0,index-8):index]]
        pool += [f"{p}{k}" for p in ("a","b") for k in range(width)]
        pins=[x,y]
        pins[rng.randrange(2)]=rng.choice([v for v in pool if v not in (x,y)])
        return [(name,op,*pins)]
    if family=="inversion": return [("aux_inv",op,x,y),(name,"NOT","aux_inv")]
    if family=="atasco": return [(name,"BUF",rng.choice(("zero","one")))]
    return [(name,{"AND":"OR","OR":"XOR","XOR":"AND"}[op],x,y)]


def main(dest):
    dest.mkdir(parents=True,exist_ok=False)
    (dest/"redes").mkdir()
    excluded,seen=prior()
    plan=dict(semilla=SEED,arquitecturas=["filas","wallace"],anchuras=[8,16],etapas=STAGES,
        familias=FAMILIES,cuota_por_celda=QUOTA,maximo_extracciones_por_celda=MAX_DRAW,
        politicas=POLICIES,principales=["guiada","fija"],segundos_pared=60,rss_agregado_bytes=2**31,
        intervalo_muestreo_s=.05,hilos_julia=1,semilla_z3=0,consulta_z3_ms=1500,
        memoria="suma RSS de los procesos de la corrida en Linux, muestreo de 50 ms",
        regla="Sin reemplazo dentro de celda. Excluir sitios piloto de cada red y mutantes de igual SHA-256. Cinco confirmados o hasta ocho extracciones. Sin sustituciones posteriores.",
        comparacion="Pares sobre los mismos defectos. Orden alternado de las políticas principales dentro de cada bloque. Exploratorias después de las dos principales.")
    save(dest/"protocolo.json",plan)
    manifest=[]
    draws=[]
    totals=[]
    network=[]
    for w in plan["anchuras"]:
        for arch in plan["arquitecturas"]:
            gates,stages=generate(arch,w)
            bank=DATA/("piloto-8b" if w==8 else "piloto-cegis-16b")
            healthy=bank/(arch+".tsv")
            assert healthy.read_bytes()==encoded(gates)
            ident=f"{arch}_{w}"
            shutil.copyfile(healthy,dest/"redes"/(ident+".tsv"))
            network.append(dict(red=ident,sha256=sha(healthy),sitios_piloto_excluidos=len(excluded[w,arch])))
            oracle=Oracle(gates) if w==16 else None
            block_order=random.Random(f"{SEED}-{ident}").randrange(2)
            within=0
            for stage in STAGES:
                for family in FAMILIES:
                    cell=f"{ident}_{stage}_{family}"
                    rng=random.Random(f"{SEED}-{cell}")
                    pool=[i for i,(n,op,*pins) in enumerate(gates) if stages.get(n)==stage and
                          n not in excluded[w,arch] and op in ("AND","OR","XOR") and
                          len(set(pins))==2 and not {"one","zero"}.intersection(pins)]
                    rng.shuffle(pool)
                    count=0
                    for j,i in enumerate(pool[:MAX_DRAW],1):
                        name=gates[i][0]
                        patch=inject(gates,i,family,w,rng)
                        bad=gates[:i]+patch+gates[i+1:]
                        digest=fingerprint(encoded(bad))
                        case=f"{cell}_{j:02}"
                        start=max(0,min(i-rng.randrange(3),len(gates)-3))
                        suspects=[g[0] for g in gates[start:start+3]]
                        window=list(candidates(bad,suspects))
                        assert len(window)==3 and all(len(line)==5 for line in window)
                        record=dict(caso=case,red=ident,ancho=w,etapa=stage,familia=family,punto=name,
                            indice=i,original=" ".join(gates[i]),sustitucion=" | ".join(" ".join(g) for g in patch),
                            sha_mutante=digest,sospechosos=" ".join(suspects),
                            ventana=" | ".join(" ".join(g) for g in window),sha_ventana=fingerprint(encoded(window)))
                        if digest in seen:
                            status,method,wit="duplicado","sha256",None
                        else:
                            status,method,wit=confirm(bad,w,oracle,dest,case)
                        seen.add(digest)
                        draws.append(dict(**record,estado=status,metodo=method))
                        if status!="confirmado": continue
                        a,b,actual,expected=wit
                        primary=["guiada","fija"] if (within+block_order)%2 else ["fija","guiada"]
                        aux=["pares","soporte_fijo"] if within%2 else ["soporte_fijo","pares"]
                        within+=1
                        manifest.append(dict(**record,a=a,b=b,salida_mutante=actual,producto=expected,
                                             orden=" ".join(primary+aux)))
                        count+=1
                        if count==QUOTA: break
                    totals.append(dict(celda=cell,elegibles=len(pool),confirmados=count))
            print(ident,within,flush=True)
    savecsv(dest/"manifiesto.csv",manifest)
    savecsv(dest/"extracciones.csv",draws)
    savecsv(dest/"celdas.csv",totals)
    savecsv(dest/"redes.csv",network)
    counts=Counter(d["estado"] for d in draws)
    print(dict(counts),len(manifest))
    save(dest/"cierre.json",dict(estados=counts,confirmados=len(manifest),celdas=len(totals),
        huellas={str(p.relative_to(dest)).replace(chr(92),"/"):sha(p) for p in sorted(dest.rglob("*")) if p.is_file()},
        fuentes={str(p.relative_to(PROJECT)).replace(chr(92),"/"):sha(p) for p in
                 [Path(__file__),HERE.parent/"piloto_16b/redes.py",HERE.parent/"piloto_16b/formal.py",
                  HERE.parent/"piloto_16b/exportar.py",HERE.parent/"piloto_ampliado/ampliar.py"]}))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("destino",type=Path)
    main(p.parse_args().destino.resolve())
