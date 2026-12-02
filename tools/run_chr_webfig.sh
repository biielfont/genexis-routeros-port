#!/bin/bash
# Arranca RouterOS CHR 7.17 en QEMU (KVM) con WebFig Y consola a la vez.
#
#   WebFig:  http://127.0.0.1:18080        (admin / ed500)
#   SSH:     ssh -p 1822 admin@127.0.0.1   (admin / ed500)
#   Telnet:  telnet 127.0.0.1 1823         (admin / ed500)
#   Serie:   socket unix /opt/ros-port/chr-serial.sock
#            python3 tools/chr_cli.py serial <salida.txt> ...
#   Telnet automatizado:
#            python3 tools/chr_cli.py telnet <salida.txt> ...
#
# Uso: run_chr_webfig.sh [imagen.img]
# La imagen original del proyecto no se toca: se trabaja sobre una copia.
set -e
IMG="${1:-/opt/ros-port/chr-7.17.img}"
rm -f /opt/ros-port/chr-serial.sock
exec qemu-system-x86_64 -enable-kvm -cpu host -m 512 -smp 2 -machine q35 \
	-drive file="$IMG",format=raw,if=virtio \
	-display none -serial unix:/opt/ros-port/chr-serial.sock,server,nowait \
	-monitor none -no-reboot \
	-netdev user,id=n0,hostfwd=tcp:127.0.0.1:18080-:80,hostfwd=tcp:127.0.0.1:1822-:22,hostfwd=tcp:127.0.0.1:1823-:23,hostfwd=tcp:127.0.0.1:18291-:8291 \
	-device e1000,netdev=n0
