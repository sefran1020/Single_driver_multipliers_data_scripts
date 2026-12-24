"""Use the benchmark authors' verifier to check the original healthy AIG files."""
import hashlib
import json
import subprocess
import tempfile
import urllib.request
from pathlib import Path

from redes_publicas import BASE,DESIGNS,DEST


def main():
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        program=work/"revsca"
        raw=urllib.request.urlopen(BASE.split("Benchmarks/")[0]+"revsca",timeout=30).read()
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()=="c58f47d071c45302e5911568e25d7006c3d4768e"
        program.write_bytes(raw)
        program.chmod(0o700)
        for name in DESIGNS:
            dest=DEST/name
            reference=urllib.request.urlopen(BASE+name+".aig",timeout=30).read()
            assert hashlib.sha256(reference).hexdigest()==json.loads((dest/"resultado.json").read_text())["sha256_aig"]
            folder=work/name
            folder.mkdir()
            (folder/"source.aig").write_bytes(reference)
            args=[str(program),"source.aig","result.txt","-u"]
            process=subprocess.run(args,cwd=folder,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
            log=process.stdout+(folder/"result.txt").read_bytes() if (folder/"result.txt").exists() else process.stdout
            (dest/"revsca.log").write_bytes(log)
            print(name,process.returncode,log[-800:],flush=True)


if __name__=="__main__":
    main()
