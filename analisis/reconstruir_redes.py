"""Rebuild the netlists derived from RevSCA-2.0, which this archive does not redistribute.

datos/redes-externas/diferencias.json stores, for each withheld file, the lines that differ from the public
design, the pin order of the conversion and the SHA-256 of the complete file. The script downloads the 20 AIG
files from the RevSCA-2.0 repository at a fixed commit, or reads them from a local folder, converts them and
applies the differences. Every input and every output is checked against its hash; nothing is written on a mismatch.

Usage, from the root of the archive (Python 3.10 or later, standard library only):
  python analisis/reconstruir_redes.py                 download and rebuild
  python analisis/reconstruir_redes.py --aig FOLDER    use <design>.aig files already on disk
"""
import argparse
import gzip
import hashlib
import io
import json
import tarfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DELTAS = "datos/redes-externas/diferencias.json"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def convert(binary, pins, reverse):
    """Binary AIG to the netlist format of the study (same rules as redes_publicas.py)."""
    stream = io.BytesIO(binary)
    kind, maximum, inputs, latches, outputs, _ = stream.readline().decode().split()
    assert kind == "aig" and (int(inputs), int(latches), int(outputs)) == (32, 0, 32)
    outs = [int(stream.readline()) for _ in range(int(outputs))]

    def delta():
        value = shift = 0
        while True:
            byte = stream.read(1)[0]
            value |= (byte & 127) << shift
            if byte < 128:
                return value
            shift += 7

    names = {0: "zero", 1: "one", **{2*i: n for i, n in enumerate(pins, 1)}}
    gates, ands = [], []

    def wire(lit):
        if lit not in names:
            names[lit] = f"inv{lit//2}"
            gates.append(f"{names[lit]} NOT {names[lit-1]}")
        return names[lit]

    for var in range(int(inputs)+1, int(maximum)+1):
        p = 2*var-delta()
        ands.append((var, p, p-delta()))
    for var, p, q in ands:
        a, b = wire(p), wire(q)
        gates.append(f"n{var} AND {a} {b}")
        names[2*var] = f"n{var}"
    for i, lit in enumerate(outs[::-1] if reverse else outs):
        source = wire(lit)
        gates.append(f"p{i} BUF {source}")
    return gates


def patch(base, ops):
    """Replace base[i:j] by the listed lines; positions refer to the public netlist."""
    out, k = [], 0
    for i, j, lines in ops:
        out += base[k:i]+lines
        k = j
    return out+base[k:]


def rebuild(record, bases):
    text = "\n".join(patch(bases[record["base"]], record["ops"]))+"\n"
    if "caso" in record:
        text = json.dumps({k: text if k == "mutante" else v for k, v in record["caso"].items()})
    data = text.encode()
    assert sha(data) == record["sha256"], record["archivo"]
    return data


def full_tar(trimmed, members, order):
    """Put the withheld members back in their original place."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(trimmed)) as src, tarfile.open(fileobj=buffer, mode="w") as out:
        kept = {m.name: m for m in src}
        for name in order:
            if name in members:
                info = tarfile.TarInfo(name)
                info.size = len(members[name])
                out.addfile(info, io.BytesIO(members[name]))
            else:
                info = kept[name]
                out.addfile(info, src.extractfile(info) if info.isfile() else None)
    return gzip.compress(buffer.getvalue(), 6, mtime=0)


def main():
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--aig", type=Path)
    folder = args.parse_args().aig
    spec = json.loads((ROOT/DELTAS).read_text(encoding="utf8"))

    def fetch(design):
        if folder:
            return (folder/f"{design}.aig").read_bytes()
        with urllib.request.urlopen(spec["fuente"]+design+".aig", timeout=60) as reply:
            return reply.read()

    with ThreadPoolExecutor(4) as pool:
        binaries = dict(zip(spec["disenos"], pool.map(fetch, spec["disenos"])))
    bases, files = {}, {}
    for design, info in spec["disenos"].items():
        assert sha(binaries[design]) == info["sha256_aig"], f"{design}.aig is not the expected file"
        bases[design] = convert(binaries[design], info["input_order"], info["reverse_outputs"])
        data = ("\n".join(bases[design])+"\n").encode()
        assert sha(data) == info["sha256"], design
        files[info["archivo"]] = data
    tars = {}
    for record in spec["archivos"]:
        data = rebuild(record, bases)
        if "miembro" in record:
            tars.setdefault(record["archivo"], {})[record["miembro"]] = data
        else:
            files[record["archivo"]] = data
    for name, members in tars.items():
        files[name] = full_tar((ROOT/name).read_bytes(), members, spec["paquetes"][name])
    for name, data in files.items():
        path = ROOT/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    print(len(bases), "public designs checked;", len(files)-len(tars), "files written and", len(tars),
          "archives completed with", sum(map(len, tars.values())), "netlists")


if __name__ == "__main__":
    main()
