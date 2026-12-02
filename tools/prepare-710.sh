#!/bin/bash
# Prepara out/uImage-563-710 con RouterOS 7.10 para la ED500 real.
set -e
P=/mnt/c/Users/BFR/Documents/GenexisLicenseWorkingNewNew/routeros-port
T=/opt/ros-port/linux-5.6.3
CROSS=/opt/toolchain/bin/mips-buildroot-linux-gnu-

cp "$P/init-initramfs.sh" /opt/ros-port/initramfs/init
chmod 755 /opt/ros-port/initramfs/init

# 7.10: el user lo arranca loader; el del init seria un duplicado.
sed -i 's/^ROS_STARTUSER=1/ROS_STARTUSER=0/' /opt/ros-port/initramfs/init

# 7.10: parser vivo; se conserva el autorun que fija admin/ed500.
python3 "$P/tools/init_autorun_710.py"

# El parser 7.10 es el original del rootfs; no se parchea ni se copia.
rm -f /opt/ros-port/initramfs/parser.fix

grep -q '^ROS_STARTUSER=0' /opt/ros-port/initramfs/init
grep -q 'autorun: conservado' /opt/ros-port/initramfs/init
[ ! -e /opt/ros-port/initramfs/parser.fix ]

cd "$T"
rm -f usr/initramfs_data.cpio usr/initramfs_data.cpio.gz usr/initramfs_data.o
make ARCH=mips CROSS_COMPILE="$CROSS" -j4 vmlinux > /opt/ros-port/build-710.log 2>&1

ENTRY=$(${CROSS}readelf -h vmlinux | awk '/Entry point/{print $4}')
[ -n "$ENTRY" ]
${CROSS}objcopy -O binary vmlinux /tmp/vmlinux-710.bin
mkdir -p "$P/out"
mkimage -A mips -O Linux -T kernel -C none -a 0x80500000 -e "$ENTRY" \
  -n "Linux 5.6.3 ED500 RouterOS 7.10" \
  -d /tmp/vmlinux-710.bin "$P/out/uImage-563-710" >/dev/null
ls -l "$P/out/uImage-563-710"
md5sum "$P/out/uImage-563-710"
echo "ENTRY=$ENTRY"
