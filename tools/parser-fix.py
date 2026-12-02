#!/usr/bin/env python3
"""H66: parser de RouterOS con el tipo de consola GUI (0xF3), como H63.

`login` lanza /nova/bin/parser al pedir la contrasena.  El binario 7.17 del
npk crea su singleton con 0x70 (VA 0x4594e8: li v1,0x70) pero dos asserts
comparan contra 0xF3 (VA 0x459528 y VA 0x48ef44): el original aborta.

H59/H63 dejan el singleton en 0xF3: el parser arranca y se registra como
consola GUI (la que usa WebFig).  H64 probo 0x70 (consola local) parcheando
los asserts y el login se colgaba; H66 vuelve al F3 de H63.

Uso: parser-fix.py <parser original> <parser.fix de salida>
"""
import sys

if len(sys.argv) != 3:
    print("uso: parser-fix.py <entrada> <salida>")
    sys.exit(2)

entrada, salida = sys.argv[1], sys.argv[2]

# Primer LOAD del ELF: VA 0x400000 -> offset 0.
BASE = 0x400000

# singleton: H63 lo deja en 0xF3 (consola GUI).
SINGLETON = 0x4594E8
SINGLETON_OK = bytes.fromhex("240300f3")   # li v1,0xf3
SINGLETON_H64 = bytes.fromhex("24030070")  # li v1,0x70

# asserts: comparan el singleton contra 0xF3; en el original ya estan en F3.
CHECKS = (
    (0x459528, bytes.fromhex("24020070"), bytes.fromhex("240200f3")),  # li v0,243
    (0x48EF44, bytes.fromhex("24040070"), bytes.fromhex("240400f3")),  # li a0,243
)

d = bytearray(open(entrada, "rb").read())

off = SINGLETON - BASE
actual = bytes(d[off:off + 4])
if actual == SINGLETON_OK:
    print("parser-fix: singleton ya en 0xF3 (offset 0x%x)" % off)
elif actual == SINGLETON_H64:
    d[off:off + 4] = SINGLETON_OK
    print("parser-fix: singleton revertido 0x70 -> 0xF3 (offset 0x%x)" % off)
else:
    print("parser-fix: bytes inesperados en el singleton 0x%x: %s" % (off, actual.hex()))
    sys.exit(1)

for va, viejo, nuevo in CHECKS:
    off = va - BASE
    actual = bytes(d[off:off + 4])
    if actual == nuevo:
        print("parser-fix: assert 0x%x ya en 0xF3" % va)
    elif actual == viejo:
        d[off:off + 4] = nuevo
        print("parser-fix: assert 0x%x 0x70 -> 0xF3 (offset 0x%x)" % (va, off))
    else:
        print("parser-fix: bytes inesperados en assert 0x%x: %s" % (va, actual.hex()))
        sys.exit(1)

open(salida, "wb").write(d)
print("parser-fix: %s (%d bytes)" % (salida, len(d)))
