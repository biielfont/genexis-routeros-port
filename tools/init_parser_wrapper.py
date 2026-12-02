#!/usr/bin/env python3
"""H74: retrasa el parser que arranca loader hasta que exista la consola.

El parser muere en 0x48ef58 porque la busqueda del objeto de consola
devuelve NULL: loader lo arranca demasiado pronto.  El init deja
/nova/bin/parser como un wrapper que duerme 20 s (heredando los fds de
loader) y luego exec /nova/bin/parser.real, ya con sermgr arriba.
"""
import sys

P = "/opt/ros-port/initramfs/init"
s = open(P, encoding="utf-8").read()

if "parser.real" in s:
    print("[i] el init ya tiene el wrapper")
    sys.exit(0)

ancla = "\t\t\tcp /parser.fix $R/parser.fix 2>/dev/null \\\n"
if ancla not in s:
    print("[!] no encontre el cp de parser.fix")
    sys.exit(1)

bloque = ancla + """\t\t\tcp /parser.fix $R/nova/bin/parser.real 2>/dev/null || true
\t\t\tcat > $R/nova/bin/parser <<'PWRAP'
#!/bin/sh
/bin/busybox sleep 20
exec /nova/bin/parser.real "$@"
PWRAP
\t\t\tchmod 755 $R/nova/bin/parser $R/nova/bin/parser.real 2>/dev/null || true
"""
s = s.replace(ancla, bloque, 1)
open(P, "w", encoding="utf-8").write(s)
print("init: wrapper de parser insertado (sleep 20 -> parser.real)")
