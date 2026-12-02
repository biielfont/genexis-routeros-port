#!/usr/bin/env python3
"""Parchea el init de la initramfs H74 para el arranque RouterOS en QEMU Malta.

Dos cambios, ambos necesarios para que el subsistema de licencia arranque:

1. ROS_FLASHKO=1: el init solo activa la carga de flash.ko si el cmdline trae
   " ros.flashko=1 " (con espacios a ambos lados), lo que no ocurre al final
   de la linea. Se fuerza para que flash.ko se cargue antes de sysinit.
2. mtdram: flash.ko lee la identidad RouterBoot del bloque "Hard" de un MTD.
   Sin mtdram no hay /dev/mtdblock0 donde el init escribe rb_hardconfig.bin.

Uso: patch_init_mtdram.py [/ruta/al/init]
"""
import re
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "/opt/ros-port/initramfs/init"
src = open(path).read()

if "ROS_FLASHKO=0\n" in src:
    src = src.replace("ROS_FLASHKO=0\n", "ROS_FLASHKO=1\n", 1)

m = re.search(r"(?m)^([ \t]*)if \[ -f /rb_hardconfig\.bin \]", src)
if not m:
    sys.exit("no encontrado el bloque rb_hardconfig en %s" % path)

ind = m.group(1)
ins = (
    ind + "# mtdram: MTD RAM que soporta la identidad RouterBoot leida por flash.ko.\n"
    + ind + "if [ -f /mtdram.ko ]; then\n"
    + ind + "\tcp /mtdram.ko $R/tmp/mtdram.ko 2>/dev/null || true\n"
    + ind + "\tchroot $R /bin/busybox insmod /tmp/mtdram.ko total_size=16777216 erase_size=4096 2>&1 | sed 's/^/  mtdram: /'\n"
    + ind + "fi\n"
)
src = src[: m.start()] + ins + src[m.start():]
open(path, "w").write(src)
print("init parcheado: ROS_FLASHKO=1 + carga de mtdram")
