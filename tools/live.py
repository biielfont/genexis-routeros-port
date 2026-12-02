#!/usr/bin/env python3
"""Consola viva del ED500: un solo proceso es dueno de COM4.

Sirve out/ por TFTP, caza el prompt de U-Boot, arranca out/uImage-563 y
despues se queda leyendo el puerto para siempre.  Cerrar y reabrir COM4
genera un break que RouterOS interpreta como Ctrl-C (mata la sesion), asi
que el puerto no se suelta nunca mientras dure la sesion.

Las ordenes se dejan en logs/live.cmd (una por linea, se borra al leer):

    @wait 5        pausa 5 s
    @enter         manda un CR
    @boot          caza U-Boot, transfiere y arranca la imagen
    /system ...    cualquier otra linea se escribe + CR

Todo el trafico queda en logs/live.log.

    python -u tools/live.py --horas 12              # arranca y se queda
    python -u tools/live.py --horas 12 --no-boot    # solo consola
"""

import argparse
import os
import socket
import sys
import threading
import time

# tftplib vive en la raiz del repo; este script se lanza desde tools/.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import serial
import tftplib

PORT = os.environ.get("ED500_PORT", "COM4")
IMG = "uImage-563"
DIR_IMG = "out"
LOG = "logs/live.log"
CMD = "logs/live.cmd"
PLACA = "192.168.1.1"
ADDR = "0x80500000"


def ip_hacia(destino, por_defecto="192.168.1.161"):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((destino, 80))
        return s.getsockname()[0]
    except OSError:
        return por_defecto
    finally:
        s.close()


class Vivo:
    def __init__(self, log=LOG, reset_dtr=False):
        os.makedirs("logs", exist_ok=True)
        self.s = serial.Serial(PORT, 115200, timeout=0.02)
        # PuTTY deja RTS y DTR altos; pyserial no.  RouterOS abre el tty con
        # CRTSCTS y, con CTS bajo, bloquea la salida para siempre (era la
        # causa de la consola "muda" tras tocar el termios).
        self.s.rtscts = False
        self.s.dtr = True
        self.s.rts = True
        if reset_dtr:
            # En algunas placas DTR va a RESET; si no esta cableado, no pasa
            # nada.  Se pulsa antes de empezar a martillear CR.
            self.s.dtr = False
            time.sleep(0.4)
            self.s.dtr = True
            print("[reset] DTR pulsado", flush=True)
        self.log = open(log, "ab")
        self.buf = b""
        self.escribir(f"\n\n### VIVO {time.strftime('%Y-%m-%d %H:%M:%S')} ###\n")

    def escribir(self, datos):
        if isinstance(datos, str):
            datos = datos.encode()
        self.log.write(datos)
        self.log.flush()

    def leer(self, segundos):
        t0, out = time.time(), b""
        while time.time() - t0 < segundos:
            d = self.s.read(4096)
            if d:
                out += d
                self.escribir(d)
                self.buf = (self.buf + d)[-200000:]
        return out

    def leer_hasta(self, agujas, segundos):
        if isinstance(agujas, bytes):
            agujas = (agujas,)
        t0, out = time.time(), b""
        while time.time() - t0 < segundos:
            d = self.s.read(4096)
            if d:
                out += d
                self.escribir(d)
                self.buf = (self.buf + d)[-200000:]
                if any(a in out for a in agujas):
                    break
        return out

    def linea(self, texto):
        for c in texto.encode():
            self.s.write(bytes([c]))
            time.sleep(0.02)
        self.s.write(b"\r")
        self.s.flush()

    def cazar_uboot(self, segundos=300):
        t0 = time.time()
        while time.time() - t0 < segundos:
            self.s.write(b"\r")
            if b"grx500 #" in self.leer(0.05):
                return True
        return False

    def arrancar(self, pc_ip, puerto_tftp):
        print("[boot] en U-Boot: preparando entorno", flush=True)
        # initcall_debug + ignore_loglevel: si el kernel se cuelga antes de
        # userspace, el ultimo "calling ..." del log dice donde.
        bootargs = ("console=ttyLTQ0,115200 panic=20 mem=224M@512M "
                    "ubi.mtd=ubi,2048,30 initcall_debug ignore_loglevel")
        for cmd in (f"setenv bootargs {bootargs}",
                    f"setenv ipaddr {PLACA}",
                    f"setenv serverip {pc_ip}",
                    f"setenv tftpdstp {puerto_tftp}"):
            self.linea(cmd)
            self.leer_hasta((b"grx500 #", b"## Error"), 3)

        tam = os.path.getsize(os.path.join(DIR_IMG, IMG))
        print(f"[boot] tftpboot {ADDR} {IMG} ({tam} B)", flush=True)
        self.linea(f"tftpboot {ADDR} {IMG}")
        out = self.leer_hasta((b"Bytes transferred", b"## Error",
                               b"TFTP error", b"Retry count exceeded"), 120)
        if b"Bytes transferred" not in out:
            print("[!] TFTP no confirmo la transferencia", flush=True)
            return False

        print("[boot] bootm", flush=True)
        self.linea(f"bootm {ADDR}")
        self.leer_hasta((b"Linux version 5.6.3", b"Kernel panic"), 90)
        return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--horas", type=float, default=12.0)
    ap.add_argument("--no-boot", action="store_true",
                    help="no arrancar; solo quedarse con la consola")
    ap.add_argument("--espera", type=float, default=1800.0,
                    help="segundos martilleando CR hasta ver U-Boot")
    ap.add_argument("--hammer", action="store_true",
                    help="martillear CR indefinidamente para cazar U-Boot en"
                         " cualquier reinicio (boton, corriente o watchdog)")
    ap.add_argument("--reset-dtr", action="store_true",
                    help="pulsar DTR al abrir (reset por hardware si esta cableado)")
    args = ap.parse_args()

    pc_ip = ip_hacia(PLACA)
    puerto = tftplib.start(DIR_IMG, out=lambda t: print(t, flush=True))
    print(f"[tftp] puerto {puerto}, sirviendo {DIR_IMG}/ a {pc_ip}",
          flush=True)

    v = Vivo(reset_dtr=args.reset_dtr)
    fin = time.time() + args.horas * 3600
    booted = False

    if not args.no_boot:
        print("[boot] martilleando CR hasta el prompt de U-Boot", flush=True)
        if v.cazar_uboot(args.espera):
            if v.arrancar(pc_ip, puerto or 69):
                booted = True
        else:
            print("[!] no he visto U-Boot en 10 min; sigo en consola",
                  flush=True)

    # Beacon UDP de la placa (liveshell): da senal de vida aunque el serie
    # y el telnet no lleguen.
    def udp():
        try:
            u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            u.bind(("0.0.0.0", 9999))
        except OSError as exc:
            print(f"[udp] no puedo escuchar en 9999: {exc}", flush=True)
            return
        with open(LOG, "ab") as f:
            while True:
                d, a = u.recvfrom(65535)
                f.write(f"\n### UDP {a[0]}:{a[1]} ###\n".encode() + d + b"\n")
                f.flush()

    threading.Thread(target=udp, daemon=True).start()
    print(f"[vivo] consola abierta; ordenes en {CMD}", flush=True)
    # El log de arranque del stock contiene "grx500 #": no confundirlo con un
    # U-Boot vivo.
    v.buf = b""
    while time.time() < fin:
        v.leer(0.2)
        if args.hammer and not booted:
            v.s.write(b"\r")
            if b"grx500 #" in v.buf[-4000:]:
                print("[hammer] U-Boot cazado", flush=True)
                v.buf = b""
                if v.arrancar(pc_ip, puerto or 69):
                    booted = True
        if not os.path.exists(CMD):
            continue
        try:
            with open(CMD, "r", encoding="utf-8", errors="replace") as f:
                lineas = [l.rstrip("\n") for l in f if l.strip()]
            os.remove(CMD)
        except OSError:
            continue
        for ln in lineas:
            if ln.startswith("@wait"):
                try:
                    seg = float(ln.split()[1])
                except (IndexError, ValueError):
                    seg = 1.0
                print(f"[cmd] espera {seg}s", flush=True)
                v.leer(min(seg, 120))
            elif ln == "@enter":
                v.linea("")
            elif ln == "@boot":
                if v.cazar_uboot(120):
                    if v.arrancar(pc_ip, puerto or 69):
                        booted = True
            else:
                print(f"[cmd] {ln}", flush=True)
                v.linea(ln)
                v.leer(0.8)

    v.s.close()
    v.log.close()


if __name__ == "__main__":
    sys.exit(main())
