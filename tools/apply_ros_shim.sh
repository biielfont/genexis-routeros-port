#!/bin/bash
# Integra ros_shim.ko en la initramfs H74 y repacka.
# Uso: apply_ros_shim.sh <rootfs.sqfs> <salida.cpio.gz>
set -e
ROOTFS="$1"
OUT="$2"
DIR=/opt/ros-port/initramfs

cp /opt/ros-port/shim/ros_shim.ko "$DIR/ros_shim.ko"
cp "$ROOTFS" "$DIR/ros.squashfs"

python3 - "$DIR/init" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()

# mtdram y shim van al directorio de modulos del overlay: /tmp no siempre
# es escribible/legible dentro del chroot en este punto del arranque.
s = s.replace("cp /mtdram.ko $R/tmp/mtdram.ko",
              "mkdir -p $R/lib/modules/5.6.3/misc; cp /mtdram.ko $R/lib/modules/5.6.3/misc/mtdram.ko")
s = s.replace("insmod /tmp/mtdram.ko",
              "insmod /lib/modules/5.6.3/misc/mtdram.ko")
# mtdram mide total_size en KiB: 16777216 eran 16 GB y vmalloc fallaba.
s = s.replace("total_size=16777216", "total_size=16384")

needle = '\t\t\techo "  H69: flash.ko solicitado (ros.flashko=1)"\n'
insert = needle + (
    '\t\t\tmkdir -p $R/lib/modules/5.6.3/misc 2>/dev/null || true\n'
    '\t\t\tif [ -f /ros_shim.ko ]; then\n'
    '\t\t\t\tcp /ros_shim.ko $R/lib/modules/5.6.3/misc/ros_shim.ko 2>/dev/null || true\n'
    '\t\t\t\tchroot $R /bin/busybox insmod /lib/modules/5.6.3/misc/ros_shim.ko 2>&1 | sed "s/^/  shim: /"\n'
    '\t\t\tfi\n'
)
if 'ros_shim.ko' not in s:
    if needle not in s:
        raise SystemExit('marcador flash.ko no encontrado')
    s = s.replace(needle, insert, 1)
else:
    s = s.replace("cp /ros_shim.ko $R/tmp/ros_shim.ko",
                  "cp /ros_shim.ko $R/lib/modules/5.6.3/misc/ros_shim.ko")
    s = s.replace("insmod /tmp/ros_shim.ko",
                  "insmod /lib/modules/5.6.3/misc/ros_shim.ko")
open(p, 'w').write(s)
print('init listo: mtdram y shim en /lib/modules/5.6.3/misc')
PY

cd "$DIR"
find . -print0 | cpio --null -o -H newc 2>/dev/null | gzip -9 > "$OUT"
ls -la "$OUT"
