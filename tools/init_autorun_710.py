#!/usr/bin/env python3
"""H80: deja vivo el autorun generado para fijar admin/ed500 en 7.10."""
P = "/opt/ros-port/initramfs/init"
s = open(P).read()
viejo = """\t\t# H52: sin scripts de arranque.  sysinit ejecuta el autorun por la
\t\t# consola y un `/user set` con el servicio user aun sin arrancar
\t\t# caduca el RPC, imprime SCRIPT ERROR y deja
\t\t# el tty sin lector (por eso teclear no hace eco).  Sin autorun no
\t\t# se toca la consola y admin conserva la contrasena de fabrica.
\t\trm -f $R/flash/autorun.scr $R/flash/rw/autorun.scr \\
\t\t      $R/flash/rw/store/autorun.scr \\
\t\t      $R/ram/pckg/branding/rw/autorun.scr \\
\t\t      $R/pckg/branding/rw/autorun.scr \\
\t\t      $R/flash/pckg/branding/rw/autorun.scr 2>/dev/null || true
\t\techo "  autorun: eliminado (H52: sin scripts de arranque)"
"""
nuevo = """\t\t# H80 (solo 7.10): parser vivo, se conserva el autorun que fija
\t\t# admin/ed500.  En 7.17 el parser abortaba y H52 lo eliminaba.
\t\techo "  autorun: conservado (H80/7.10)"
"""
if viejo not in s:
    # variante: buscar desde el comentario H52 hasta el echo
    i = s.find("\t\t# H52: sin scripts de arranque.")
    if i < 0:
        print("[!] no encontre el bloque H52")
        raise SystemExit(1)
    j = s.find('\t\techo "  autorun: eliminado', i)
    if j < 0:
        print("[!] no encontre el final del bloque H52")
        raise SystemExit(1)
    j = s.find("\n", j) + 1
    s = s[:i] + nuevo + s[j:]
else:
    s = s.replace(viejo, nuevo, 1)
open(P, "w").write(s)
print("autorun H52 reabilitado en el init de pruebas")
