# Third-party material

**RevSCA-2.0 multipliers.** The public designs come from [RevSCA-2.0](https://github.com/amahzoon/RevSCA-2.0) at commit
`ca95f1cd7a48e98efa1846324c45ee5fcaf47b15`. Its README states "Copyright (c) 2020 Group of Computer Architecture. All Rights
Reserved." The netlists are therefore not included. `datos/redes-externas/diferencias.json` holds only the lines that this
study added, and `analisis/reconstruir_redes.py` obtains the designs from their source. The files `revsca.log` are the output
of the RevSCA-2.0 program on those designs, and `extracciones.csv` quotes the single gate that each fault replaced.

**Tools, not included.** Berkeley ABC, AMulet2 (`35e21b4`), Pacheck2 (`3bcaa1a`), Z3 (5.4.1.0) and Julia (1.12.4) were run as external programs.
Their licences apply to them.
