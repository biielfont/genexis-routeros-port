#!/bin/bash
# Arranca RouterOS CHR 7.17 en QEMU (KVM) con WebFig en 127.0.0.1:18080.
# Uso: run_chr_webfig.sh [imagen.img]
# La imagen original del proyecto no se toca: se trabaja sobre una copia.
set -e
IMG="${1:-/opt/ros-port/chr-7.17.img}"
exec qemu-system-x86_64 -enable-kvm -cpu host -m 512 -smp 2 -machine q35 \
	-drive file="$IMG",format=raw,if=virtio \
	-display none -serial file:/opt/ros-port/chr-serial.log -monitor none -no-reboot \
	-netdev user,id=n0,hostfwd=tcp:127.0.0.1:18080-:80,hostfwd=tcp:127.0.0.1:18291-:8291 \
	-device e1000,netdev=n0
