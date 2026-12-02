#!/bin/bash
# Compara los simbolos UND de flash.ko con los exportados por el kernel Malta
# (Module.symvers) y por el resto de modulos de RouterOS.
# Uso: check_module_symbols.sh [/ruta/flash.ko]
NM=/opt/toolchain/bin/mips-buildroot-linux-gnu-nm
KO=${1:-/mnt/ros/lib/modules/5.6.3/misc/flash.ko}

$NM -u "$KO" 2>/dev/null | awk '{print $2}' | sort -u > /tmp/und.txt
cut -f2 /opt/ros-port/malta-src/Module.symvers 2>/dev/null | sort -u > /tmp/exp.txt
find /mnt/ros/lib/modules/5.6.3 -name '*.ko' -exec $NM -g --defined-only {} \; 2>/dev/null \
    | awk 'NF>=3{print $3}' | sort -u > /tmp/mods.txt

echo "=== faltan (ni kernel ni modulos) ==="
comm -23 /tmp/und.txt <(sort -u /tmp/exp.txt /tmp/mods.txt)
echo "=== total UND: $(wc -l < /tmp/und.txt) ==="
