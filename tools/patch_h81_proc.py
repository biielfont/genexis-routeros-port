#!/usr/bin/env python3
"""H81: montar /proc con /bin/busybox antes de leer /proc/cmdline.

El init usaba `mount` a secas antes de fijar PATH; si el mount fallaba,
`cat /proc/cmdline` devolvia vacio y NINGUN bootarg ros.* se aplicaba
(reset, reallogin, parserfix, zerorand).  Aqui se monta con la ruta
absoluta y se deja la cmdline en el log serie como evidencia.
"""
import sys

P = "/opt/ros-port/initramfs/init"
s = open(P, encoding="utf-8").read()

if "H81:" in s:
    print("[i] H81 ya aplicado")
    sys.exit(0)

viejo = (
    "[ -r /proc/cmdline ] || mount -t proc proc /proc 2>/dev/null\n"
    'case " $(cat /proc/cmdline 2>/dev/null) " in\n'
)
nuevo = (
    "[ -r /proc/cmdline ] || /bin/busybox mount -t proc proc /proc 2>/dev/null\n"
    'ROSCMDLINE="$(/bin/busybox cat /proc/cmdline 2>/dev/null)"\n'
    'echo "  H81: cmdline=[$ROSCMDLINE]"\n'
    'case " $ROSCMDLINE " in\n'
)
if viejo not in s:
    print("[!] no encontre el bloque de /proc/cmdline")
    sys.exit(1)
s = s.replace(viejo, nuevo, 1)
open(P, "w", encoding="utf-8").write(s)
print("H81 aplicado")
