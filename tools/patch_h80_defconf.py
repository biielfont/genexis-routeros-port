#!/usr/bin/env python3
"""H80: defconf personalizado que fija la contrasena de admin.

sysinit ejecuta /rw/defconf-custom al terminar un reset (mecanismo de
branding).  Aprovechamos para fijar admin/ed500 con el propio motor de
configuracion de RouterOS, sin tocar binarios ni el hash a mano.
"""
import sys

P = "/opt/ros-port/initramfs/init"
s = open(P, encoding="utf-8").read()

if "defconf-custom" in s:
    print("[i] ya existe el defconf personalizado")
    sys.exit(0)

viejo = (
    '\t\t\tif [ "$ROS_RESET" = 1 ]; then\n'
    "\t\t\t\ttouch $R/flash/RESET $R/flash/rw/RESET 2>/dev/null || true\n"
)
nuevo = (
    '\t\t\tif [ "$ROS_RESET" = 1 ]; then\n'
    "\t\t\t\ttouch $R/flash/RESET $R/flash/rw/RESET 2>/dev/null || true\n"
    "\t\t\t\t# H80: defconf de marca: fija admin/ed500 con el motor nativo.\n"
    "\t\t\t\tprintf '/user set admin password=ed500\\n' > $R/flash/rw/defconf-custom 2>/dev/null || true\n"
    "\t\t\t\t: > $R/ram/DEFCONF 2>/dev/null || true\n"
    "\t\t\t\t: > $R/flash/rw/DEFCONF_CONFIRM 2>/dev/null || true\n"
)
if viejo not in s:
    print("[!] no encontre el bloque RESET")
    sys.exit(1)
s = s.replace(viejo, nuevo, 1)
open(P, "w", encoding="utf-8").write(s)
print("H80 aplicado: /rw/defconf-custom = /user set admin password=ed500")
