#!/usr/bin/env python3
"""H82: parsear TODOS los bootargs ros.*.

En sh, `case` ejecuta solo la primera rama que coincide.  Con un unico case,
pasar ros.zerorand=1 (o ros.parserfix=0) impedia que se aplicaran
ros.reallogin=1 y ros.reset=1.  Aqui se recorre cada argumento por separado.
"""
import re
import sys

P = "/opt/ros-port/initramfs/init"
s = open(P, encoding="utf-8").read()

if "ROSA" in s:
    print("[i] H82 ya aplicado")
    sys.exit(0)

inicio = s.find('case " $ROSCMDLINE " in')
if inicio < 0:
    print("[!] no encontre el case de bootargs")
    sys.exit(1)
fin = s.find("\nesac\n", inicio)
if fin < 0:
    print("[!] no encontre el esac")
    sys.exit(1)
fin += len("\nesac\n")

bloque = """for ROSA in $ROSCMDLINE; do
\tcase "$ROSA" in
\t\tros.shell=0) ROS_SHELL=0 ;;
\t\tros.shell=1) ROS_SHELL=1 ;;
\t\tros.post=0) ROS_POST=0 ;;
\t\tros.nonetmods=1) ROS_NONETMODS=1 ;;
\t\tros.tickwatch=1) ROS_TICKWATCH=1 ;;
\t\tros.startuser=0) ROS_STARTUSER=0 ;;
\t\tros.autorun=min) ROS_AUTORUN=min ;;
\t\tros.liveshell=0) ROS_LIVESHELL=0 ;;
\t\tros.zerorand=1) ROS_ZERORAND=1 ;;
\t\tros.parserfix=0) ROS_PARSERFIX=0 ;;
\t\tros.reallogin=1) ROS_REALLOGIN=1 ;;
\t\tros.reset=1) ROS_RESET=1 ;;
\t\tros.netup=0) ROS_NETUP=0 ;;
\t\tros.liveshell=1) ROS_LIVESHELL=1 ;;
\t\tros.liveshell=only) ROS_LIVESHELL=only ;;
\t\tros.flashko=1) ROS_FLASHKO=1 ;;
\tesac
done
"""
s = s[:inicio] + bloque + s[fin:]
open(P, "w", encoding="utf-8").write(s)
print("H82 aplicado: bucle de bootargs")
