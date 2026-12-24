"""Match the physical AIG pin layout to AMulet2's structural ordering rule."""
import re
import time

from exportar import export
from verificador import AMULET, PAC, external, product, read, sha, target_ok


def arrange(path, width):
    lines=path.read_text().splitlines()
    n=2*width
    outputs=list(map(int,lines[n+1:2*n+1]))
    gates=[list(map(int,line.split())) for line in lines[2*n+1:]]
    base=[(s,k) for k in range(width) for s in "ab"]
    first=next((set(g[1:]) for g in gates if g[0]==outputs[0]),set())
    for pins,expected in [(base,"BTOR"), (sorted(base),"ABC"), (sorted(base,key=lambda x:(x[0]=="a",x[1])),"ABC")]:
        original=[2*(base.index(pin)+1) for pin in pins[:2]]
        if (set(original)==first) != (expected=="BTOR"):
            continue
        index={2*(i+1):2*(pins.index(pin)+1) for i,pin in enumerate(base)}
        def remap(lit):
            return index.get(lit & ~1,lit & ~1) ^ (lit & 1)
        body=[str(remap(o)) for o in outputs]
        for lhs,x,y in gates:
            hi,lo=sorted((remap(x),remap(y)),reverse=True)
            body.append(f"{lhs} {hi} {lo}")
        path.write_text("\n".join(lines[:n+1]+body)+"\n")
        return pins,expected
    raise ValueError("No compatible input layout")


def formal(net,folder,deadline,width):
    folder.mkdir()
    path=folder/"red.aag"
    export(net,path,width)
    pins,layout=arrange(path,width)
    args=["-certify","red.aag","entrada.pol","prueba.pac","objetivo.pol"]
    for stage,program,argv in (("amulet",AMULET,args),("pacheck",PAC,args[-3:])):
        remaining=deadline-time.monotonic()
        if remaining<=0:
            return dict(estado="tiempo_agotado",fase=stage)
        proc=external(folder,program,argv,remaining)
        (folder/(stage+".log")).write_text(proc.stdout+proc.stderr)
        if proc.returncode in (124,137):
            return dict(estado="tiempo_agotado",fase=stage)
        if stage=="amulet":
            lines=proc.stdout.splitlines()
            assert any("assuming ordering as in" in line and layout in line for line in lines)
            if proc.returncode==1 and "[amulet2] INCORRECT MULTIPLIER" in lines:
                bits=(folder/"red.cex").read_text().splitlines()[0]
                assert re.fullmatch(rf"[01]{{{2*width}}}",bits)
                a,b=[sum(int(bit)<<k for (s,k),bit in zip(pins,bits) if s==side) for side in "ab"]
                actual=product(read(net),a,b,width)
                assert actual!=a*b, (a,b,actual)
                return dict(estado="contraejemplo",motor="AMulet2",a=a,b=b,salida=actual,producto=a*b,layout=layout)
            assert "[amulet2] CORRECT MULTIPLIER" in lines and target_ok(folder/"objetivo.pol",width)
        if proc.returncode:
            raise RuntimeError((stage,proc.returncode,proc.stderr[-500:]))
    return dict(estado="certificado",sha256=sha(net),motor="AMulet2+Pacheck2",layout=layout)
