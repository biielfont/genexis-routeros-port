#!/usr/bin/env python3
"""H79: ros.zerorand=1 alimenta /dev/urandom con ceros hasta que user crea admin.

RouterOS 7 crea el admin por defecto con una contrasena aleatoria leida de
/dev/urandom.  En un arranque limpio (store en tmpfs) montamos un fichero de
ceros sobre /dev/urandom antes de que arranque user y lo desmontamos en cuanto
ha creado el usuario, de modo que la contrasena generada es determinista y se
puede probar por consola.  Idempotente.
"""
import sys

P = "/opt/ros-port/initramfs/init"
s = open(P, encoding="utf-8").read()

if "ROS_ZERORAND" in s:
    print("[i] ya existe ROS_ZERORAND")
    sys.exit(0)

s = s.replace(
    "ROS_PARSERFIX=1\n",
    "ROS_PARSERFIX=1\n"
    "# H79: /dev/urandom de ceros mientras user crea el admin (lab).\n"
    "ROS_ZERORAND=0\n",
    1,
)
s = s.replace(
    '\t*" ros.parserfix=0 "*) ROS_PARSERFIX=0 ;;\n',
    '\t*" ros.zerorand=1 "*) ROS_ZERORAND=1 ;;\n'
    '\t*" ros.parserfix=0 "*) ROS_PARSERFIX=0 ;;\n',
    1,
)

ancla = (
    "\t\t\t\t( cd $R && chroot $R /bin/busybox setsid /bin/busybox sh -c "
    "'while :; do while [ ! -S /ram/novasock ]"
)
if ancla not in s:
    print("[!] no encontre el arranque de user")
    sys.exit(1)

bloque = """\t\t\tif [ "$ROS_ZERORAND" = 1 ]; then
\t\t\t\t( cd $R && chroot $R /bin/busybox setsid /bin/busybox sh -c '
\t\t\t\t\t/bin/busybox dd if=/dev/zero of=/flash/rw/zero4 bs=4096 count=1 2>/dev/null
\t\t\t\t\t/bin/busybox mount -o bind /flash/rw/zero4 /dev/urandom
\t\t\t\t\techo "ZERORAND on up=$(/bin/busybox cat /proc/uptime)" >> /flash/rw/zerorand.log
\t\t\t\t\twhile ! /bin/busybox pidof user >/dev/null 2>&1; do /bin/busybox sleep 1; done
\t\t\t\t\t/bin/busybox sleep 8
\t\t\t\t\t/bin/busybox umount /dev/urandom
\t\t\t\t\techo "ZERORAND off up=$(/bin/busybox cat /proc/uptime)" >> /flash/rw/zerorand.log
\t\t\t\t' ) >/dev/null 2>&1 &
\t\t\t\techo "  H79: /dev/urandom = ceros hasta que user arranque"
\t\t\tfi
"""
s = s.replace(ancla, bloque + ancla, 1)
open(P, "w", encoding="utf-8").write(s)
print("H79 aplicado: ros.zerorand=1")
