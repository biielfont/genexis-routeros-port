#!/usr/bin/env python3
"""H72: parser con tipo de consola 0x70 (serie), no 0xF3 (GUI).

Evidencia: parser muere con SIGSEGV en 0x48ef58 (`sb zero,0(zero)`) tras
llamar a 0x40f9c0 con a0=0xF3 y recibir NULL.  El objeto de consola que
existe en este arranque es el serie (0x70), que es ademas el singleton
original.  Se fuerzan los tres puntos a 0x70.
"""
import sys

BASE = 0x400000
PARCHES = {
    0x4594E8: bytes.fromhex("24030070"),  # li v1,0x70  (singleton)
    0x459528: bytes.fromhex("24020070"),  # li v0,0x70  (assert)
    0x48EF44: bytes.fromhex("24040070"),  # li a0,0x70  (assert que crashea)
}


def main():
    if len(sys.argv) != 3:
        print("uso: make-parser70.py <parser original> <salida>")
        return 2
    d = bytearray(open(sys.argv[1], "rb").read())
    for va, word in PARCHES.items():
        off = va - BASE
        print("%#x: %s -> %s" % (va, d[off:off + 4].hex(), word.hex()))
        d[off:off + 4] = word
    open(sys.argv[2], "wb").write(d)
    print("escrito %s (%d bytes)" % (sys.argv[2], len(d)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
