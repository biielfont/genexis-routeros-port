#!/bin/bash
# Arranca RouterOS (rootfs mipsbe + initramfs Malta) en QEMU con el puerto
# 80 del invitado reenviado a 18080 del host.
#
#   tools/run_qemu_h74.sh            # ttyS0 a fichero (segundo plano)
#   tools/run_qemu_h74.sh stdio      # ttyS0 a la consola actual
set -u

KERNEL="${KERNEL:-/opt/ros-port/malta-src/vmlinux}"
INITRD="${INITRD:-/opt/ros-port/malta-initramfs.cpio.gz}"
SERIAL="${1:-file:/opt/ros-port/h74-console.log}"

exec qemu-system-mips \
	-M malta \
	-cpu 24Kf \
	-m 256M \
	-kernel "$KERNEL" \
	-initrd "$INITRD" \
	-display none \
	-serial "$SERIAL" \
	-serial telnet:127.0.0.1:4444,server,nowait \
	-netdev "user,id=n0,net=192.168.1.0/24,host=192.168.1.1,hostfwd=tcp:0.0.0.0:18080-192.168.1.2:80,hostfwd=tcp:0.0.0.0:18291-192.168.1.2:8291" \
	-device e1000,netdev=n0 \
	-monitor none \
	-no-reboot \
	-append "console=ttyS0 panic=1"
