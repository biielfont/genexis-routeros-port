#!/bin/bash
# Genera evidence/qemu-license-wall.txt con extractos reales de los logs del
# arranque de RouterOS 7.17 en QEMU Malta (kernel UP 4K sin modversions).
OUT=/mnt/c/Users/BFR/Documents/GenexisLicenseWorkingNewNew/routeros-port/evidence/qemu-license-wall.txt
REPO=/mnt/c/Users/BFR/Documents/GenexisLicenseWorkingNewNew/routeros-port

{
echo "# QEMU Malta + RouterOS 7.17: muro de licencia (2026-12-02)"
echo
echo "## Kernel Malta construido (UP, paginas 4K, sin modversions)"
grep -a -m1 'Linux version' /opt/ros-port/h74-mtd.log
echo
echo "## vermagic del kernel"
grep -a -o '5\.6\.3 mod_unload[ -~]*' /opt/ros-port/malta-src/vmlinux | head -1
echo
echo "## vermagic de flash.ko (RouterOS)"
/opt/toolchain/bin/mips-buildroot-linux-gnu-readelf -p .modinfo \
    /mnt/ros/lib/modules/5.6.3/misc/flash.ko 2>/dev/null | grep vermagic
echo
echo "## Simbolos que flash.ko necesita y no existen ni en el kernel ni en ningun modulo"
bash "$REPO/tools/check_module_symbols.sh"
echo
echo "## Carga de flash.ko desde el init (el formato ya se acepta)"
grep -a 'flash.ko:' /opt/ros-port/h74-mtd.log | head -2
echo
echo "## sysinit: muere por licencia antes de arrancar www"
grep -a -A2 'Starting services' /opt/ros-port/h74-mtd.log | head -4
grep -a -A1 'Demo license' /opt/ros-port/h74-mtd.log | head -3
echo
echo "## HTTP al puerto reenviado (hostfwd 18080 -> 192.168.1.2:80)"
echo 'curl -sS -m 6 http://127.0.0.1:18080/  =>  codigo=000, 0 bytes, timeout'
echo
echo "## Conclusion"
echo "RouterOS valida la licencia contra la identidad RouterBoot leida por flash.ko,"
echo "que depende del driver SPI rb400_spi_* y de is_music_lite/mips_machgroup del"
echo "kernel parcheado de MikroTik. Un kernel Malta vanilla no los tiene: sin"
echo "flash.ko no hay /dev/flash, sysinit sale con 'Demo license expired!' y no"
echo "arranca /nova/bin/www, asi que no hay puerto HTTP que abrir."
} > "$OUT"
echo "escrito $OUT"
