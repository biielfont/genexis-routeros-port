#!/usr/bin/env python3
"""H69: deja libre port@5 (lan1, el puerto donde esta el cable del ED500)
y pone ether1..3 en port@2/3/4.  Idempotente; se ejecuta dentro de WSL.

    python3 tools/dts-lan1.py

El mapa del switch (PHY mii 02..05) es:
    port@2 -> lan4, port@3 -> lan3, port@4 -> lan2, port@5 -> lan1
El cable esta en lan1 (live.log: "lan1: Link is Up"), asi que port@5 se
reserva para Linux sin ros-name y net crea ether1..3 en los otros tres.
"""
import re
import sys

P = "/opt/ros-port/linux-5.6.3/arch/mips/boot/dts/intel-mips/norrland.dts"

s = open(P, encoding="utf-8").read()
MAP = {2: "ether1", 3: "ether2", 4: "ether3", 5: None}


def repl(m):
    n = int(m.group(1))
    nombre = MAP[n]
    if nombre:
        return 'port@%d { ros-name = "%s"; };' % (n, nombre)
    return 'port@%d { };' % n


nuevo, n = re.subn(r'port@([2-5])\s*\{[^}]*\};', repl, s)
if n != 4:
    print("FALLO: esperaba 4 bloques port@2..port@5, encontrados %d" % n)
    sys.exit(1)

for num, nombre in MAP.items():
    if nombre:
        esperado = 'port@%d { ros-name = "%s"; };' % (num, nombre)
    else:
        esperado = 'port@%d { };' % num
    if esperado not in nuevo:
        print("FALLO: falta %r" % esperado)
        sys.exit(1)

if nuevo != s:
    open(P, "w", encoding="utf-8").write(nuevo)
    print("DTS: port@5 libre (lan1); ether1..3 en port@2/3/4")
else:
    print("DTS: ya estaba (port@5 libre; ether1..3 en port@2/3/4)")

for i, l in enumerate(nuevo.splitlines(), 1):
    if 44 <= i <= 52:
        print("%4d %s" % (i, l))
