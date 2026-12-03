#!/usr/bin/env python3
"""H78: bootarg ros.parserfix=0 para no montar parser.fix.

El parser parcheado muere con SIGSEGV al abrir la sesion de login en este
rootfs; con el timeout de sysinit ya ampliado se puede probar el parser
original.  Idempotente.
"""
import sys

P = "/opt/ros-port/initramfs/init"
s = open(P, encoding="utf-8").read()

if "ROS_PARSERFIX" in s:
    print("[i] el init ya tiene ROS_PARSERFIX")
    sys.exit(0)

s = s.replace(
    "ROS_RESET=0\n",
    "ROS_RESET=0\n"
    "# H78: bind de parser.fix a los 60 s; ros.parserfix=0 usa el original.\n"
    "ROS_PARSERFIX=1\n",
    1,
)
s = s.replace(
    '\t*" ros.reallogin=1 "*) ROS_REALLOGIN=1 ;;\n',
    '\t*" ros.parserfix=0 "*) ROS_PARSERFIX=0 ;;\n'
    '\t*" ros.reallogin=1 "*) ROS_REALLOGIN=1 ;;\n',
    1,
)
viejo = "\t\tif [ -f /parser.fix ]; then\n"
nuevo = '\t\tif [ "$ROS_PARSERFIX" = 1 ] && [ -f /parser.fix ]; then\n'
if viejo not in s:
    print("[!] no encontre el if de parser.fix")
    sys.exit(1)
s = s.replace(viejo, nuevo, 1)

fin = "\t\t\t' ) >/dev/null 2>&1 &\n\t\tfi\n"
nuevo_fin = (
    "\t\t\t' ) >/dev/null 2>&1 &\n"
    "\t\telse\n"
    '\t\t\techo "  H78: parser.fix DESACTIVADO (ros.parserfix=0); parser original"\n'
    "\t\tfi\n"
)
if fin not in s:
    print("[!] no encontre el cierre del bloque parser.fix")
    sys.exit(1)
s = s.replace(fin, nuevo_fin, 1)

open(P, "w", encoding="utf-8").write(s)
print("H78 aplicado: ros.parserfix=0")
