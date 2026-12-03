#!/usr/bin/env python3
"""Login real por la consola serie de RouterOS mipsbe en QEMU Malta.

Se conecta a la UART expuesta como socket unix por QEMU, espera el prompt,
escribe usuario y contrasena byte a byte (el login de RouterOS no usa FIFO)
y ejecuta comandos. Guarda la transcripcion cruda y una version limpia.

    python3 tools/malta_login_probe.py --sock /opt/ros-port/malta-serial.sock \
        --log evidence/malta-webfig/serial-session.txt \
        --cmd "/system resource print" --cmd "/ip address print"

Con --password repetido prueba varias contrasenas en prompts sucesivos.
"""
import argparse
import os
import re
import socket
import sys
import time

ANSI = re.compile(rb"\x1b\[[0-9;?]*[A-Za-z]")
CTRL = re.compile(rb"[\x00-\x08\x0b-\x1f]")


class Console:
    def __init__(self, path, timeout=60):
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.settimeout(0.5)
        self.s.connect(path)
        self.buf = b""
        self.timeout = timeout

    def read(self, seconds):
        t0 = time.time()
        while time.time() - t0 < seconds:
            try:
                d = self.s.recv(4096)
            except socket.timeout:
                continue
            if not d:
                break
            self.buf += d
        return self.buf

    def wait(self, needles, seconds):
        if isinstance(needles, (bytes, bytearray)):
            needles = (needles,)
        t0 = time.time()
        while time.time() - t0 < seconds:
            if any(n.lower() in self.buf.lower() for n in needles):
                return True
            self.read(0.2)
        return False

    def send(self, text, pause=0.04):
        for b in text.encode() + b"\r":
            self.s.sendall(bytes([b]))
            time.sleep(pause)
        self.read(0.4)

    def clean(self, data):
        data = ANSI.sub(b"", data).replace(b"\r", b"")
        data = CTRL.sub(b"", data)
        return data.decode("utf-8", "replace")

    def close(self):
        self.s.close()


def intenta(c, user, clave):
    et = clave if clave else "vacia"
    c.buf = b""
    c.send(user)
    if not c.wait((b"Password:",), 15):
        print(f"[{et}] no pide Password; cola:")
        print(c.clean(c.buf[-800:]))
        return False
    c.buf = b""
    c.send(clave)
    time.sleep(1.5)
    if c.wait((b"[admin@",), 20):
        print(f"[ok] sesion iniciada con contrasena {et}", flush=True)
        return True
    bajo = c.buf.lower()
    if b"new password" in bajo or b"repeat new password" in bajo:
        print(f"[{et}] pide cambiar contrasena; fijando ed500", flush=True)
        c.buf = b""
        c.send("ed500")
        c.wait((b"Repeat", b"repeat"), 10)
        c.buf = b""
        c.send("ed500")
        if c.wait((b"[admin@",), 15):
            print("[ok] sesion iniciada tras fijar ed500", flush=True)
            return True
    print(f"[{et}] sin sesion; cola:")
    print(c.clean(c.buf[-600:]))
    return False


def login(c, user, claves):
    print("[i] esperando Login...", flush=True)
    for clave in claves:
        if not c.wait((b"Login:",), c.timeout):
            print("[!] no aparecio Login; cola:")
            print(c.clean(c.buf[-2000:]))
            return False
        if intenta(c, user, clave):
            return True
        # Deja el buffer limpio para el siguiente prompt.
        c.wait((b"Login:",), 10)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sock", default="/opt/ros-port/malta-serial.sock")
    ap.add_argument("--user", default="admin")
    ap.add_argument("--password", action="append", default=None)
    ap.add_argument("--log", default="/opt/ros-port/malta-login.txt")
    ap.add_argument("--cmd", action="append", default=[])
    ap.add_argument("--timeout", type=int, default=60)
    args = ap.parse_args()

    claves = args.password or ["ed500"]
    os.makedirs(os.path.dirname(args.log) or ".", exist_ok=True)
    raw = open(args.log, "wb")
    c = Console(args.sock, args.timeout)
    # El prompt pudo pintarse antes de conectar (chardev descarta la salida
    # sin cliente); un CR hace que login lo repita.
    c.send("", 0)
    c.read(1.0)
    ok = False
    try:
        ok = login(c, args.user, claves)
        if ok:
            for cmd in args.cmd or ["/system resource print"]:
                c.buf = b""
                print(f"\n>>> {cmd}", flush=True)
                c.send(cmd, 0.012)
                c.wait((b"[admin@",), 15)
                print(c.clean(c.buf), flush=True)
                raw.write(c.buf)
        return 0 if ok else 2
    finally:
        raw.close()
        c.close()


if __name__ == "__main__":
    sys.exit(main())
