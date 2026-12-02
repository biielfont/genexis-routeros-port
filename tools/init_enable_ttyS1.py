#!/usr/bin/env python3
"""H70: consola de diagnostico en ttyS1 dentro del rootfs de RouterOS.

QEMU Malta expone ttyS0 (consola RouterOS) y ttyS1 (este shell).  El shell
se lanza antes de switch_root con chroot al newroot, asi que sobrevive y
comparte /proc, /ram y /flash con sysinit.  Tambien apaga el espia que
escribia en ttyS0 y tapaba el login.
"""
import sys

P = "/opt/ros-port/initramfs/init"
s = open(P, encoding="utf-8").read()

spy_on = """if true; then
\t\t\t\t( chroot $R /bin/busybox sh /bin/spy ) >/dev/null 2>&1 &
\t\t\t\techo "  H51: espia probado (ps/unix/ram/catlog) + parser a mano a up=85"
\t\t\tfi
"""
if spy_on not in s:
    print("[!] no encontre el bloque del espia activo")
    sys.exit(1)

tty = """
\t\t\t# H70: shell root de diagnostico en ttyS1 (segundo serie de QEMU),
\t\t\t# dentro del newroot.  No toca ttyS0: el login de RouterOS sigue
\t\t\t# intacto mientras desde aqui se ve /proc, /ram y /flash.
\t\t\t[ -c /dev/ttyS1 ] || mknod -m 600 /dev/ttyS1 c 4 65 2>/dev/null
\t\t\t( while : ; do
\t\t\t\tchroot $R /bin/busybox sh -c 'exec /bin/busybox sh' \\
\t\t\t\t\t</dev/ttyS1 >/dev/ttyS1 2>&1
\t\t\t\t/bin/busybox sleep 2
\t\t\t  done ) >/dev/null 2>&1 &
\t\t\techo "  H70: shell de diagnostico en ttyS1"
"""

spy_off = spy_on.replace("if true; then", "if false; then")
s = s.replace(spy_on, spy_off + tty, 1)
open(P, "w", encoding="utf-8").write(s)
print("init: espia ttyS0 apagado, shell ttyS1 insertado")
