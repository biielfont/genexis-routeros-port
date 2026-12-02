#!/bin/bash
# Initramfs H79 (init simple) + shim RouterBOARD + flash.ko antes de sysinit.
# Uso: prepare_h79_shim.sh <rootfs.sqfs> <salida.cpio.gz>
set -e
ROOTFS="$1"
OUT="$2"
DIR=/opt/ros-port/h79

rm -rf "$DIR"
cp -a /opt/ros-port/initramfs "$DIR"
cp /tmp/mi/init "$DIR/init"
chmod 755 "$DIR/init"
rm -f "$DIR/license.key" "$DIR/mtdram.ko" "$DIR/ros_shim.ko"
cp /opt/ros-port/shim/ros_shim.ko "$DIR/ros_shim.ko"
cp "$ROOTFS" "$DIR/ros.squashfs"

python3 - "$DIR/init" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
needle = '\t\texec switch_root $R /sbin/sysinit start\n'
insert = (
    '\t\tcp /ros_shim.ko $R/lib/modules/5.6.3/misc/ros_shim.ko 2>/dev/null || true\n'
    '\t\tchroot $R /bin/busybox insmod /lib/modules/5.6.3/misc/ros_shim.ko 2>&1 | sed "s/^/  shim: /"\n'
    '\t\tchroot $R /bin/busybox insmod /lib/modules/5.6.3/misc/flash.ko 2>&1 | sed "s/^/  flash.ko: /"\n' + needle
)
if 'ros_shim.ko' not in s:
    if needle not in s:
        raise SystemExit('marcador switch_root no encontrado')
    s = s.replace(needle, insert, 1)
    open(p, 'w').write(s)
    print('init H79 parcheado: shim + flash.ko antes de sysinit')
else:
    print('init ya parcheado')
PY

cd "$DIR"
find . -print0 | cpio --null -o -H newc 2>/dev/null | gzip -9 > "$OUT"
ls -la "$OUT"
