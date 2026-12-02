#!/usr/bin/env python3
"""Corrige la linea del shell de diagnostico ttyS1 del init de pruebas."""
P = "/opt/ros-port/initramfs/init"
lines = open(P).read().splitlines(True)
n = 0
for i, l in enumerate(lines):
    if "ttyS1" in l and "chroot" in l and "exec /bin/busybox sh" in l:
        lines[i] = ("\t\t\t\t/bin/busybox chroot $R /bin/busybox sh -c "
                    "'exec /bin/busybox sh' <$R/dev/ttyS1 >$R/dev/ttyS1 2>&1\n")
        n += 1
open(P, "w").writelines(lines)
print("lineas ttyS1 corregidas:", n)
for l in lines:
    if "ttyS1" in l and "chroot" in l:
        print(repr(l))
