#!/usr/bin/env python3
"""H73: parser que no aborta si la busqueda de consola devuelve NULL.

En 0x48ef50 esta `bnez v0, 0x48ef60`; si v0==NULL cae en 0x48ef58
(`sb zero,0(zero)`) y muere con SIGSEGV.  Se cambia por `b 0x48ef60`
(rama incondicional).  El delay slot `lui v0,0x4c` deja v0=0x4c0000, el
objeto global por defecto, y el `sw` posterior va a BSS valida.
"""
import sys

BASE = 0x400000
PARCHES = {
    0x4594E8: bytes.fromhex("240300f3"),  # singleton F3 (como la imagen)
    0x459528: bytes.fromhex("240200f3"),  # assert F3
    0x48EF44: bytes.fromhex("240400f3"),  # assert F3
    0x48EF50: bytes.fromhex("10000003"),  # b 0x48ef60 (antes bnez)
}


def main():
    if len(sys.argv) != 3:
        print("uso: make-parser-branch.py <parser> <salida>")
        return 2
    d = bytearray(open(sys.argv[1], "rb").read())
    for va, word in PARCHES.items():
        off = va - BASE
        print("%#x: %s -> %s" % (va, d[off:off + 4].hex(), word.hex()))
        d[off:off + 4] = word
    open(sys.argv[2], "wb").write(d)
    print("escrito %s" % sys.argv[2])
    return 0


if __name__ == "__main__":
    sys.exit(main())
