#!/usr/bin/env python3
"""H75: store real de la CHR + eth0 con IP en Malta + ros.liveshell=1.

Tres fallos de la ronda anterior:

1. El store sintetico de Malta arranca vacio: `user` no tiene ningun
   usuario y el login rechaza admin/ed500 y admin/vacio.  La CHR 7.17
   (misma version) tiene un cfg.0000 real con admin/ed500; se copia como
   semilla en /flash/rw/store antes de switch_root.

2. En Malta la unica NIC es eth0 (pcnet).  El H58 construia br0 con
   lan1..lan4, que no existen, y el H47 solo miraba br0: eth0 se quedaba
   sin IP y el hostfwd 18080 no tenia destino.

3. `ros.liveshell=1` no se parseaba (solo existia el caso =0), asi que el
   H52 nunca arrancaba.

Idempotente: si el init ya tiene cada bloque, no lo duplica.
"""
import sys

P = "/opt/ros-port/initramfs/init"
s = open(P, encoding="utf-8").read()
changed = []

# --- 1. parseo de ros.liveshell=1 ---------------------------------------
viejo = "\t*\" ros.liveshell=0 \"*) ROS_LIVESHELL=0 ;;\n"
nuevo = (viejo +
         "\t*\" ros.liveshell=1 \"*) ROS_LIVESHELL=1 ;;\n"
         "\t*\" ros.liveshell=only \"*) ROS_LIVESHELL=only ;;\n")
if "ros.liveshell=1 " not in s:
    if viejo not in s:
        print("[!] no encontre el case de ros.liveshell")
        sys.exit(1)
    s = s.replace(viejo, nuevo, 1)
    changed.append("ros.liveshell=1/only")

# --- 2a. red pre-sysinit: eth0 directo si no hay puertos DSA ------------
viejo = """\t\t\t\t$B brctl addbr br0 2>/dev/null
\t\t\t\tfor n in lan1 lan2 lan3 lan4; do
\t\t\t\t\t$B ifconfig $n up 2>/dev/null
\t\t\t\t\t$B brctl addif br0 $n 2>/dev/null
\t\t\t\tdone
\t\t\t\t$B ifconfig br0 192.168.1.2 netmask 255.255.255.0 up 2>/dev/null
"""
nuevo = """\t\t\t\tif [ -d /sys/class/net/lan1 ]; then
\t\t\t\t\t$B brctl addbr br0 2>/dev/null
\t\t\t\t\tfor n in lan1 lan2 lan3 lan4; do
\t\t\t\t\t\t$B ifconfig $n up 2>/dev/null
\t\t\t\t\t\t$B brctl addif br0 $n 2>/dev/null
\t\t\t\t\tdone
\t\t\t\t\t$B ifconfig br0 192.168.1.2 netmask 255.255.255.0 up 2>/dev/null
\t\t\t\tfi
\t\t\t\t# Malta/QEMU: pcnet crea eth0 y no hay lan*; DHCP de QEMU
\t\t\t\t# entrega 192.168.1.2 (dhcpstart), el mismo destino del hostfwd.
\t\t\t\tif [ -d /sys/class/net/eth0 ]; then
\t\t\t\t\t$B ifconfig eth0 192.168.1.2 netmask 255.255.255.0 up 2>/dev/null
\t\t\t\tfi
"""
if "H75: eth0 pre-sysinit" not in s:
    if viejo not in s:
        print("[!] no encontre el bloque br0 del H58")
        sys.exit(1)
    s = s.replace(viejo, nuevo.replace("Malta/QEMU: pcnet", "H75: eth0 pre-sysinit; Malta/QEMU: pcnet"), 1)
    changed.append("eth0 pre-sysinit")

# --- 2b. H47: IP en eth0 antes de sysinit --------------------------------
viejo = "\t\t\t$B sleep 2\n\t\t\techo \"  H47: ifconfig br0 ="
nuevo = """\t\t\t$B sleep 2
\t\t\tif [ -d /sys/class/net/eth0 ]; then
\t\t\t\t$B ifconfig eth0 192.168.1.2 netmask 255.255.255.0 up 2>/dev/null
\t\t\t\techo "  H75: eth0 listo para hostfwd ($($B ifconfig eth0 2>&1 | grep 'inet addr' | tr '\\n' ' '))"
\t\t\tfi
\t\t\techo "  H47: ifconfig br0 ="
"""
if "H75: eth0 listo para hostfwd" not in s:
    if viejo not in s:
        print("[!] no encontre el marcador H47 sleep 2")
        sys.exit(1)
    s = s.replace(viejo, nuevo, 1)
    changed.append("eth0 H47")

# --- 3. semilla del store antes de switch_root ---------------------------
viejo = "\t\t\techo \"  lanzando /sbin/sysinit (switch_root)\"\n"
nuevo = """\t\t\tif [ -f /chr-cfg.0000 ] && [ ! -s $R/flash/rw/store/cfg.0000 ]; then
\t\t\t\tcp /chr-cfg.0000 $R/flash/rw/store/cfg.0000 2>/dev/null \\
\t\t\t\t\t&& chmod 600 $R/flash/rw/store/cfg.0000 2>/dev/null \\
\t\t\t\t\t&& echo "  H75: store sembrado con cfg.0000 de la CHR 7.17 (admin/ed500)"
\t\t\tfi
\t\t\techo "  lanzando /sbin/sysinit (switch_root)"
"""
if "H75: store sembrado" not in s:
    if viejo not in s:
        print("[!] no encontre el marcador de switch_root")
        sys.exit(1)
    s = s.replace(viejo, nuevo, 1)
    changed.append("store seed")

if not changed:
    print("[i] el init ya tiene H75")
    sys.exit(0)

open(P, "w", encoding="utf-8").write(s)
print("H75 aplicado: " + ", ".join(changed))
