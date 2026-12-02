#!/usr/bin/env python3
"""Login real de RouterOS en la consola serie de QEMU Malta.

Arranca el kernel H69 (Malta) con la initramfs/rootfs reales, espera el
prompt `MikroTik Login:`, escribe usuario y contrasena byte a byte (el login
de RouterOS no usa FIFO) y, si entra, ejecuta comandos de prueba.

    python3 tools/qemu_malta_login.py [--password ed500] [--cmd ...]

Salida: /opt/ros-port/qemu-login.log (bytes crudos de la consola).
"""
import argparse
import os
import re
import select
import subprocess
import sys
import time

KERNEL = "/opt/ros-port/linux-5.6.3/vmlinux"
LOG = "/opt/ros-port/qemu-login.log"
ANSI = re.compile(rb"\x1b\[[0-9;?]*[A-Za-z]")


class QemuConsole:
    def __init__(self, log_path=LOG, timeout_boot=180, cpu="24Kf"):
        self.log = open(log_path, "wb")
        self.buf = b""
        self.q = subprocess.Popen(
            ["qemu-system-mips", "-M", "malta", "-cpu", cpu, "-m", "256M",
             "-kernel", KERNEL, "-display", "none", "-serial", "stdio",
             "-monitor", "none", "-no-reboot",
             "-append", "console=ttyS0 panic=1"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, bufsize=0)
        self.fd = self.q.stdout.fileno()
        self.timeout_boot = timeout_boot

    def leer(self, segundos):
        t0 = time.time()
        out = b""
        while time.time() - t0 < segundos:
            r, _, _ = select.select([self.fd], [], [], 0.2)
            if r:
                d = os.read(self.fd, 4096)
                if not d:
                    break
                out += d
                self.buf += d
                self.log.write(d)
                self.log.flush()
        return out

    def esperar(self, needles, segundos):
        if isinstance(needles, (bytes, bytearray)):
            needles = (needles,)
        t0 = time.time()
        while time.time() - t0 < segundos:
            if any(n.lower() in self.buf.lower() for n in needles):
                return True
            self.leer(0.2)
        return False

    def escribir(self, texto, pausa=0.05):
        for b in texto.encode() + b"\r":
            self.q.stdin.write(bytes([b]))
            self.q.stdin.flush()
            time.sleep(pausa)
        self.leer(0.4)

    def limpio(self, data):
        data = ANSI.sub(b"", data).replace(b"\r", b"")
        return data.decode("utf-8", "replace")

    def cerrar(self):
        try:
            self.q.terminate()
            self.q.wait(timeout=5)
        except Exception:
            try:
                self.q.kill()
            except Exception:
                pass
        self.log.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default="admin")
    ap.add_argument("--password", default="ed500")
    ap.add_argument("--cpu", default="24Kf",
                    help="CPU QEMU Malta; 24Kf tiene FPU (24Kc se cuelga en _save_fp_context)")
    ap.add_argument("--cmd", action="append", default=[])
    args = ap.parse_args()

    comandos = args.cmd or [
        "/system resource print",
        "/system identity print",
        "/system license print",
    ]

    c = QemuConsole(cpu=args.cpu)
    sesion = False
    try:
        print("[i] arrancando QEMU Malta, esperando login...", flush=True)
        if not c.esperar((b"MikroTik Login:", b"Login:"), c.timeout_boot):
            print("[!] no aparecio el prompt; cola de consola:")
            print(c.limpio(c.buf[-2500:]))
            return 2
        print("[ok] prompt de login presente", flush=True)
        # En Malta el prompt sale a up~33 s y el init aplica parser.fix a
        # up~61 s; en placa el prompt sale a ~140 s, asi que esperar aqui
        # solo asegura que el bind ya esta hecho en ambos casos.
        print("[i] esperando 45 s al bind de parser.fix...", flush=True)
        time.sleep(45)

        # Primero la contrasena del autorun; si no, la de fabrica (vacia).
        intentos = [args.password] + ([""] if args.password else [])
        for i, clave in enumerate(intentos):
            et = clave if clave else "vacia"
            if i:
                if not c.esperar((b"Login:", b"login:"), 10):
                    print("[!] no vuelve el prompt de login")
                    break
            c.buf = b""
            c.escribir(args.user)
            if not c.esperar((b"Password:", b"password:"), 15):
                print(f"[{et}] no pide contrasena; salida:")
                print(c.limpio(c.buf[-1500:]))
                continue
            c.buf = b""
            c.escribir(clave)
            if not clave:
                # Tras la vacia, login puede estar en un "new password>"
                # silencioso: mandar la nueva dos veces.
                time.sleep(2)
                c.escribir("ed500")
                time.sleep(2)
                c.escribir("ed500")
            # 40 s: los timeouts de RouterOS son reales en este kernel.
            c.esperar((b"[admin@", b"Login failed", b"login:", b"new password",
                       b"Repeat new password"), 45)
            bajo = c.buf.lower()
            if b"new password" in bajo or b"repeat new password" in bajo:
                print(f"[{et}] pide cambiar la contrasena; fijando ed500", flush=True)
                c.buf = b""
                c.escribir("ed500")
                c.esperar((b"repeat", b"Repeat"), 10)
                c.escribir("ed500")
                c.esperar((b"[admin@", b"[admin@"), 20)
            if b"[admin@" in c.buf:
                sesion = True
                print(f"[ok] sesion iniciada con contrasena {et}", flush=True)
                break
            print(f"[{et}] sin sesion: {c.limpio(c.buf[-600:]).strip()!r}",
                  flush=True)

        if not sesion:
            print("[!] login NO demostrado; cola de consola:")
            print(c.limpio(c.buf[-4000:]))
            return 3

        for cmd in comandos:
            c.buf = b""
            print(f"\n>>> {cmd}", flush=True)
            c.escribir(cmd, 0.015)
            c.esperar((b"[admin@",), 10)
            print(c.limpio(c.buf), flush=True)
        print("\n[ok] login real demostrado por consola serie")
        return 0
    finally:
        c.cerrar()


if __name__ == "__main__":
    sys.exit(main())
