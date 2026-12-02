#!/usr/bin/env python3
"""Login RouterOS en ttyS0 + inspeccion en vivo por ttyS1 (QEMU Malta).

Prueba las dos contrasenas posibles (la del autorun y la de fabrica vacia)
y, mientras login autentica, mira en ttyS1 los procesos parser/login, sus
fds/wchan, el bind de /nova/bin/parser y los logs de /flash/rw.
"""
import argparse
import os
import select
import socket
import subprocess
import sys
import threading
import time

KERNEL = "/opt/ros-port/linux-5.6.3/vmlinux"
BB = "/bin/busybox"


class Tty0(threading.Thread):
    def __init__(self, proc):
        super().__init__(daemon=True)
        self.proc = proc
        self.fd = proc.stdout.fileno()
        self.buf = bytearray()
        self.lock = threading.Lock()
        self.log = open("/opt/ros-port/probe-ttyS0.log", "wb")
        self.start()

    def run(self):
        while True:
            r, _, _ = select.select([self.fd], [], [], 0.5)
            if not r:
                continue
            d = os.read(self.fd, 4096)
            if not d:
                return
            with self.lock:
                self.buf += d
            self.log.write(d)
            self.log.flush()

    def get(self):
        with self.lock:
            return bytes(self.buf)

    def clear(self):
        with self.lock:
            self.buf.clear()

    def wait(self, needles, timeout):
        if isinstance(needles, (bytes, str)):
            needles = (needles,)
        needles = tuple(n.encode() if isinstance(n, str) else n for n in needles)
        t0 = time.time()
        while time.time() - t0 < timeout:
            b = self.get().lower()
            if any(n.lower() in b for n in needles):
                return True
            time.sleep(0.1)
        return False

    def send(self, text, pause=0.05):
        for ch in text.encode() + b"\r":
            self.proc.stdin.write(bytes([ch]))
            self.proc.stdin.flush()
            time.sleep(pause)


class Tty1:
    def __init__(self):
        self.s = None
        self.log = open("/opt/ros-port/probe-ttyS1.log", "wb")
        for _ in range(30):
            try:
                self.s = socket.create_connection(("127.0.0.1", 4444), 1)
                break
            except OSError:
                time.sleep(0.5)
        if self.s is None:
            raise RuntimeError("ttyS1: no pude conectar a 4444")
        self.s.settimeout(0.2)
        self.buf = b""

    def _raw(self, timeout):
        t0 = time.time()
        out = b""
        while time.time() - t0 < timeout:
            try:
                d = self.s.recv(4096)
            except socket.timeout:
                continue
            if not d:
                break
            out += d
        return out

    @staticmethod
    def _strip(data):
        out = bytearray()
        i = 0
        while i < len(data):
            if data[i] == 0xFF and i + 1 < len(data):
                cmd = data[i + 1]
                i += 3 if cmd in (251, 252, 253, 254) else 2
                continue
            out.append(data[i])
            i += 1
        return bytes(out)

    def leer(self, timeout=0.4):
        d = self._strip(self._raw(timeout))
        if d:
            self.buf += d
            self.log.write(d)
            self.log.flush()
        return d

    def esperar(self, texto, timeout):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if texto.encode() in self.buf:
                return True
            self.leer(0.2)
        return False

    def enviar(self, texto):
        self.s.sendall(texto.encode() + b"\n")

    def cmd(self, texto, timeout=6):
        marca = "__FIN_%d__" % int(time.time() * 1000)
        self.buf = b""
        self.enviar(f"echo __INI__; {texto}; echo {marca}")
        t0 = time.time()
        while time.time() - t0 < timeout:
            self.leer(0.15)
            if marca.encode() in self.buf:
                break
        txt = self.buf.decode("utf-8", "replace").replace("\r", "")
        ini = txt.find("__INI__")
        fin = txt.rfind(marca)
        if ini >= 0:
            txt = txt[ini + len("__INI__"):fin if fin > ini else None]
        return txt.strip()

    def cerrar(self):
        try:
            self.s.close()
        finally:
            self.log.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=200)
    args = ap.parse_args()

    q = subprocess.Popen(
        ["qemu-system-mips", "-M", "malta", "-cpu", "24Kc", "-m", "256M",
         "-kernel", KERNEL, "-display", "none", "-serial", "stdio",
         "-serial", "telnet:127.0.0.1:4444,server,nowait",
         "-monitor", "none", "-no-reboot",
         "-append", "console=ttyS0 panic=1"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, bufsize=0)

    t0 = Tty0(q)
    t1 = None
    try:
        t1 = Tty1()
        t1.enviar("")
        t1.esperar("#", 10)
        t1.enviar("export PATH=/bin:/sbin:/usr/bin:/usr/sbin")
        t1.enviar("echo PROBE_READY")
        t1.esperar("PROBE_READY", 10)
        print("[ok] shell ttyS1 en el newroot", flush=True)

        print("[i] esperando MikroTik Login...", flush=True)
        if not t0.wait((b"MikroTik Login:", b"Login:"), args.boot):
            print("[!] sin prompt; cola:")
            print(t0.get()[-3000:].decode("utf-8", "replace"))
            return 2
        print("[ok] prompt de login", flush=True)

        print("=== parser original en el prompt ===", flush=True)
        for c in (f"P=$({BB} pidof parser); echo pid=$P; "
                  f"{BB} cat /proc/$P/status 2>&1 | {BB} head -8; "
                  f"{BB} ls -l /proc/$P/fd 2>&1",
                  f"for p in /proc/[0-9]*; do l=$({BB} readlink $p/fd/0 2>/dev/null); "
                  f"case \"$l\" in *tty*) echo \"$p -> $l\";; esac; done"):
            print(f"$ {c}\n{t1.cmd(c)}\n", flush=True)

        print("[i] esperando a que el bind de parser.fix este aplicado...", flush=True)
        for i in range(90):
            estado = t1.cmd(f"{BB} md5sum /nova/bin/parser /parser.fix 2>&1", 2)
            md5s = [l.split()[0] for l in estado.splitlines()
                    if l.strip().endswith("/nova/bin/parser")
                    or l.strip().endswith("/parser.fix")]
            if len(md5s) >= 2 and md5s[0] == md5s[1]:
                print(f"[ok] parser parcheado aplicado (+{i}s)", flush=True)
                break
            if i % 10 == 0:
                print(f"[i] bind aun no (+{i}s): {estado.strip()!r}", flush=True)
            time.sleep(1)
        print(t1.cmd(f"{BB} cat /flash/rw/parserbind.log 2>&1; "
                     f"{BB} ps | {BB} grep parser", 5), flush=True)

        print("=== relanzando parser ya parcheado ===", flush=True)
        print(t1.cmd(f"{BB} setsid /nova/bin/parser </dev/null "
                     f">/flash/rw/parser.out 2>&1 & "
                     f"{BB} sleep 2; {BB} ps | {BB} grep parser || echo SIN_PARSER; "
                     f"{BB} ls -l /ram/userseq.console 2>&1; "
                     f"{BB} cat /flash/rw/parser.out 2>&1", 10), flush=True)

        print("=== intento de fijar admin/ed500 con el binario user ===", flush=True)
        for c in ("/nova/bin/user set user admin password=ed500 2>&1; echo rc=$?",
                  "/nova/bin/user set admin password=ed500 2>&1; echo rc=$?",
                  "/nova/bin/user --help 2>&1 | /bin/busybox head -20; echo rc=$?"):
            print(f"$ {c}\n{t1.cmd(c, 12)}\n", flush=True)

        print("=== antes del login ===")
        for c in (f"{BB} ps | {BB} grep -E 'parser|login|log$'",
                  f"{BB} ls -l /nova/bin/parser /parser.fix",
                  f"{BB} md5sum /nova/bin/parser /parser.fix",
                  f"{BB} cat /flash/rw/parserbind.log 2>&1",
                  f"{BB} ls -l /ram",
                  f"{BB} grep -E 'userseq|conssock|novasock' /proc/net/unix"):
            print(f"$ {c}\n{t1.cmd(c)}\n", flush=True)

        print(t1.cmd(f"{BB} ls -l /nova/bin/parser /ram/userseq.console 2>&1", 5),
              flush=True)

        sesion = False
        for intento, clave in enumerate(("ed500", "")):
            et = clave or "vacia"
            if intento and not t0.wait((b"Login:", b"login:"), 10):
                print(f"[{et}] no vuelve el prompt de login")
                break
            t0.clear()
            t0.send("admin")
            if not t0.wait((b"Password:", b"password:"), 15):
                print(f"[{et}] no pide contrasena; cola:")
                print(t0.get()[-1500:].decode("utf-8", "replace"))
                continue
            print(f"[{et}] Password recibido; enviando clave", flush=True)
            t0.clear()
            t0.send(clave)

            vistos = set()
            t_ini = time.time()
            while time.time() - t_ini < 25:
                salida = t1.cmd(f"{BB} ps | {BB} grep -E 'parser|login' || true", 1.2)
                for linea in salida.splitlines():
                    linea = linea.strip()
                    if not linea or linea in vistos:
                        continue
                    vistos.add(linea)
                    print(f"[ps +{time.time()-t_ini:4.1f}s] {linea}", flush=True)
                    if "parser" in linea or "login" in linea:
                        pid = linea.split()[0]
                        if pid.isdigit():
                            for c in (f"{BB} cat /proc/{pid}/status 2>&1 | {BB} head -12",
                                      f"{BB} cat /proc/{pid}/wchan 2>&1",
                                      f"{BB} cat /proc/{pid}/syscall 2>&1",
                                      f"{BB} ls -l /proc/{pid}/fd 2>&1",
                                      f"{BB} tr '\\0' ' ' </proc/{pid}/cmdline 2>&1"):
                                print(f"$ {c}\n{t1.cmd(c, 2)}\n", flush=True)
                if t0.wait((b"[admin@", b"Login failed", b"new password",
                            b"Repeat new password", b"SCRIPT ERROR"), 0.1):
                    break
                if clave == "" and time.time() - t_ini > 12:
                    # La vacia no responde: probar si la sesion existe a ciegas.
                    t0.send("/system resource print", 0.02)
                    t0.wait((b"uptime", b"version", b"Login:"), 8)
                    break

            txt = t0.get().decode("utf-8", "replace")
            print(f"[{et}] ttyS0: {txt.strip()[-800:]!r}", flush=True)
            if "[admin@" in txt:
                sesion = True
                break
            if "new password" in txt.lower() or "repeat new password" in txt.lower():
                print("[i] RouterOS pide fijar contrasena; usando ed500", flush=True)
                t0.clear()
                t0.send("ed500")
                t0.wait((b"repeat", b"Repeat"), 8)
                t0.send("ed500")
                if t0.wait((b"[admin@",), 15):
                    sesion = True
                break

        print("=== despues del intento ===")
        for c in (f"{BB} ps",
                  "cat /flash/rw/parserbind.log 2>&1",
                  "ls -l /ram",
                  f"{BB} grep -E 'userseq|conssock|novasock' /proc/net/unix",
                  f"{BB} tail -c 2500 /ram/startup.catlog 2>&1",
                  "dmesg 2>&1 | /bin/busybox tail -20"):
            print(f"$ {c}\n{t1.cmd(c)}\n", flush=True)

        if sesion:
            print("[ok] SESION INICIADA", flush=True)
            return 0
        print("[!] login no confirmado", flush=True)
        return 3
    finally:
        try:
            q.terminate()
            q.wait(timeout=5)
        except Exception:
            try:
                q.kill()
            except Exception:
                pass
        if t1:
            t1.cerrar()
        t0.log.close()


if __name__ == "__main__":
    sys.exit(main())
