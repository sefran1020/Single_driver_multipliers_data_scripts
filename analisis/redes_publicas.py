"""Check the input/output convention and proof eligibility of public 16-bit AIGs."""
import hashlib
import io
import json
import sys
import time
import urllib.request
from pathlib import Path

from oraculo_8b import DATA, simulate
from replay_proposals import inputs_and_product, patterns

BASE="https://raw.githubusercontent.com/amahzoon/RevSCA-2.0/ca95f1cd7a48e98efa1846324c45ee5fcaf47b15/Benchmarks/unsigned_multipliers/"
DESIGNS=("16bit-BP-DT-LF","16bit-SP-DT-LF")
DEST=DATA/"redes-publicas"


def read_aig(binary):
    stream=io.BytesIO(binary)
    kind,maximum,inputs,latches,outputs,ands=stream.readline().decode().split()
    assert kind=="aig" and (int(inputs),int(latches),int(outputs))==(32,0,32)
    assert int(maximum)==int(inputs)+int(ands)
    outs=[int(stream.readline()) for _ in range(int(outputs))]
    def delta():
        result=0
        shift=0
        while True:
            byte=stream.read(1)[0]
            result |= (byte&127)<<shift
            if byte<128:
                return result
            shift+=7
    nodes=[]
    for var in range(int(inputs)+1,int(maximum)+1):
        p=2*var-delta()
        q=p-delta()
        assert 0<=q<=p<2*var
        nodes.append((var,p,q))
    return nodes,outs


def netlist(nodes,outs,pins):
    names={0:"zero",1:"one",**{2*i:name for i,name in enumerate(pins,1)}}
    gates=[]
    def wire(literal):
        if literal not in names:
            name=f"inv{literal//2}"
            gates.append([name,"NOT",names[literal-1]])
            names[literal]=name
        return names[literal]
    for var,p,q in nodes:
        name=f"n{var}"
        gates.append([name,"AND",wire(p),wire(q)])
        names[2*var]=name
    for i,p in enumerate(outs):
        gates.append([f"p{i}","BUF",wire(p)])
    return gates


def identify(binary):
    nodes,outs=read_aig(binary)
    inputs,product=inputs_and_product(patterns(16),16)
    for rev in (False,True):
        bits=list(range(16))[::-1] if rev else list(range(16))
        for interleaved in (True,False):
            pins=([f"{s}{i}" for i in bits for s in "ab"] if interleaved else
                  [f"{s}{i}" for s in "ab" for i in bits])
            for reversed_outputs in (False,True):
                gates=netlist(nodes,outs[::-1] if reversed_outputs else outs,pins)
                result=simulate(gates,inputs,None,0)
                if all(result[f"p{k}"]==col for k,col in enumerate(product)):
                    return gates,dict(input_order=pins,reverse_outputs=reversed_outputs)
    raise ValueError("No product bit convention matched the fixed test vectors.")


def main():
    import resource
    resource.setrlimit(resource.RLIMIT_AS,(2**31,2**31))
    folder=Path(__file__).resolve().parent
    sys.path[:0]=[str(folder/"campana"),str(folder/"piloto_16b")]
    from verificador import formal
    DEST.mkdir(exist_ok=True)
    for design in DESIGNS:
        root=DEST/design
        root.mkdir(exist_ok=True)
        if (root/"resultado.json").exists():
            continue
        binary=urllib.request.urlopen(BASE+design+".aig",timeout=30).read()
        gates,order=identify(binary)
        net=root/"sana.tsv"
        net.write_bytes("".join(" ".join(g)+"\n" for g in gates).encode())
        start=time.monotonic()
        try:
            result=formal(net,root/"prueba",start+60,16)
        except RuntimeError as error:
            result=dict(estado="error_herramienta",detalle=str(error))
        record=dict(diseno=design,fuente=BASE+design+".aig",sha256_aig=hashlib.sha256(binary).hexdigest(),
                    **order,veredicto=result,segundos=time.monotonic()-start)
        (root/"resultado.json").write_text(json.dumps(record,indent=2)+"\n")
        print(design,result,flush=True)


if __name__=="__main__":
    main()
