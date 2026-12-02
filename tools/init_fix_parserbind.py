#!/usr/bin/env python3
"""H71: arregla el bind de parser.fix en el init generado.

El subshell terminaba en `>> $R/flash/rw/parserbind.log`, pero /flash/rw
todavia no existe cuando se lanza (se crea tras montar el tmpfs).  El shell
no puede abrir el redirect y el subshell muere sin ejecutar el bind.  Se
redirige a /dev/null, se crea /flash/rw dentro del chroot y, tras el bind,
se mata el parser viejo para que log/sysinit recarguen el parcheado.
"""
import sys

P = "/opt/ros-port/initramfs/init"
s = open(P, encoding="utf-8").read()

viejo = """\t\t\t( chroot $R /bin/busybox sh -c '
\t\t\t\t/bin/busybox sleep 60
\t\t\t\techo "H69 parser bind: up=$(/bin/busybox cat /proc/uptime)" >> /flash/rw/parserbind.log
\t\t\t\t/bin/busybox mount -o bind /parser.fix /nova/bin/parser
\t\t\t\trc=$?
\t\t\t\techo "H69 parser bind rc=$rc" >> /flash/rw/parserbind.log
\t\t\t\texit $rc
\t\t\t' ) >> $R/flash/rw/parserbind.log 2>&1 &
"""
nuevo = """\t\t\t( chroot $R /bin/busybox sh -c '
\t\t\t\t/bin/busybox sleep 60
\t\t\t\t/bin/busybox mkdir -p /flash/rw
\t\t\t\techo "H69 parser bind: up=$(/bin/busybox cat /proc/uptime)" >> /flash/rw/parserbind.log
\t\t\t\t/bin/busybox mount -o bind /parser.fix /nova/bin/parser
\t\t\t\trc=$?
\t\t\t\techo "H69 parser bind rc=$rc" >> /flash/rw/parserbind.log
\t\t\t\tfor p in $(/bin/busybox pidof parser); do /bin/busybox kill -9 $p; done
\t\t\t\texit $rc
\t\t\t' ) >/dev/null 2>&1 &
"""

if viejo not in s:
    print("[!] no encontre el bloque parserbind exacto")
    sys.exit(1)
if nuevo.split("\n")[0] in s and "mkdir -p /flash/rw" in s:
    print("[i] el init ya tiene el arreglo")
    sys.exit(0)
s = s.replace(viejo, nuevo, 1)
open(P, "w", encoding="utf-8").write(s)
print("init: parserbind con redirect /dev/null + mkdir + recarga del parser")
