#!/usr/bin/env python3
"""H74b: deja el bloque del parser sintacticamente valido.

- elimina la copia temprana suelta de /parser.fix sobre /nova/bin/parser
- copia /parser.fix a /nova/bin/parser.real
- deja /nova/bin/parser como wrapper: sleep 20 y exec parser.real
- conserva el bind a los 60 s como respaldo para el parser que lanza login
"""
P = "/opt/ros-port/initramfs/init"
s = open(P, encoding="utf-8").read()

ini = s.index("\t\tif [ -f /parser.fix ]; then")
fin = s.index("\t\t# Contrasena inicial de admin.")
nuevo = """\t\tif [ -f /parser.fix ]; then
\t\t\tcp /parser.fix $R/parser.fix 2>/dev/null || true
\t\t\tchmod 755 $R/parser.fix 2>/dev/null || true
\t\t\t# H74: loader arranca parser antes de que exista el objeto de
\t\t\t# consola y el parser aborta en 0x48ef58.  El wrapper hereda los
\t\t\t# fds de loader, espera 20 s a sermgr y exec el parser real.
\t\t\tcp /parser.fix $R/nova/bin/parser.real 2>/dev/null || true
\t\t\tcat > $R/nova/bin/parser <<'PWRAP'
#!/bin/sh
/bin/busybox sleep 20
exec /nova/bin/parser.real "$@"
PWRAP
\t\t\tchmod 755 $R/nova/bin/parser $R/nova/bin/parser.real 2>/dev/null || true
\t\t\techo "  H69: parser parcheado en parser.real; wrapper sleep 20"
\t\t\t# 60 s: respaldo para el parser que lanza login si el wrapper
\t\t\t# ya no existe.  sstore/sermgr estan arriba y login aun no
\t\t\t# ha pintado el prompt (~100 s).
\t\t\t( chroot $R /bin/busybox sh -c '
\t\t\t\t/bin/busybox sleep 60
\t\t\t\t/bin/busybox mkdir -p /flash/rw
\t\t\t\techo "H69 parser bind: up=$(/bin/busybox cat /proc/uptime)" >> /flash/rw/parserbind.log
\t\t\t\t/bin/busybox mount -o bind /parser.fix /nova/bin/parser
\t\t\t\trc=$?
\t\t\t\techo "H69 parser bind rc=$rc" >> /flash/rw/parserbind.log
\t\t\t\texit $rc
\t\t\t' ) >/dev/null 2>&1 &
\t\tfi
"""
s = s[:ini] + nuevo + s[fin:]
open(P, "w", encoding="utf-8").write(s)
print("bloque del parser reescrito")
