#!/usr/bin/env python3
"""H77: estado real del parser 7.10 por ttyS1, sin bloquear con user."""
import os
import select
import socket
import subprocess
import sys
import threading
import time

KERNEL = "/opt/ros-port/linux-5.6.3/vmlinux"
BB = "/bin/busybox"


class T0(threading.Thread):
    def __init__(self, p):
        super().__init__(daemon=True)
        self.p = p
        self.fd = p.stdout.fileno()
        self.buf = bytearray()
        self.lock = threading.Lock()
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

    def get(self):
        with self.lock:
            return bytes(self.buf)

    def wait(self, needle, timeout):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if needle.encode().lower() in self.get().lower():
                return True
            time.sleep(0.1)
        return False

    def send(self, text):
        for ch in text.encode() + b"\r":
            self.p.stdin.write(bytes([ch]))
            self.p.stdin.flush()
            time.sleep(0.05)


class T1:
    def __init__(self):
        self.s = None
        for _ in range(40):
            try:
                self.s = socket.create_connection(("127.0.0.1", 4444), 1)
                break
            except OSError:
                time.sleep(0.5)
        if not self.s:
            raise RuntimeError("sin ttyS1")
        self.s.settimeout(0.2)
        self.buf = b""

    @staticmethod
    def strip(d):
        o = bytearray(); i = 0
        while i < len(d):
            if d[i] == 0xFF and i + 1 < len(d):
                i += 3 if d[i + 1] in (251, 252, 253, 254) else 2
                continue
            o.append(d[i]); i += 1
        return bytes(o)

    def read(self, t=0.4):
        t0 = time.time()
        while time.time() - t0 < t:
            try:
                d = self.s.recv(4096)
            except socket.timeout:
                continue
            if not d:
                break
            self.buf += self.strip(d)
        return self.buf

    def cmd(self, text, t=8):
        mark = "FIN%d" % int(time.time() * 1000)
        self.s.sendall(("echo INI; %s; echo %s\n" % (text, mark)).encode())
        t0 = time.time()
        while time.time() - t0 < t:
            self.read(0.15)
            if mark.encode() in self.buf:
                break
        raw = self.buf.decode("utf-8", "replace").replace("\r", "")
        i = raw.find("INI"); j = raw.rfind(mark)
        return raw[i + 3:j if j > i else None].strip()


def main():
    q = subprocess.Popen(
        ["qemu-system-mips", "-M", "malta", "-cpu", "24Kf", "-m", "256M",
         "-kernel", KERNEL, "-display", "none", "-serial", "stdio",
         "-serial", "telnet:127.0.0.1:4444,server,nowait",
         "-monitor", "none", "-no-reboot",
         "-append", "console=ttyS0 panic=1"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, bufsize=0)
    t0 = T0(q); t1 = None
    try:
        t1 = T1()
        t1.s.sendall(b"\n")
        time.sleep(2)
        print("[ttyS1] inicial:", t1.read(2).decode("utf-8", "replace")[-300:], flush=True)
        print("[i] esperando Login", flush=True)
        print("[login]", t0.wait("MikroTik Login:", 180), flush=True)
        for c in (f"{BB} ps",
                  f"{BB} dmesg | {BB} tail -n 50",
                  f"{BB} cat /proc/net/unix | {BB} grep -E 'novasock|conssock|userseq|storereg'",
                  f"{BB} ls -l /ram /flash/rw/store /flash/rw/store/user 2>&1",
                  f"P=$({BB} pidof parser); echo P=$P; {BB} ls -l /proc/$P/fd 2>&1; {BB} cat /proc/$P/wchan 2>&1; echo"):
            print(f"\n$ {c}\n{t1.cmd(c, 10)}", flush=True)
        print("\n[i] admin + vacia", flush=True)
        t0.send("admin")
        print("[Password]", t0.wait("Password:", 15), flush=True)
        t0.buf.clear()
        t0.send("")
        time.sleep(12)
        print("[ttyS0]", t0.get().decode("utf-8", "replace")[-800:], flush=True)
        for c in (f"{BB} ps",
                  f"{BB} dmesg | {BB} tail -n 60",
                  f"P=$({BB} pidof parser); echo P=$P; {BB} ls -l /proc/$P/fd 2>&1; {BB} cat /proc/$P/wchan 2>&1; echo",
                  f"{BB} ls -l /ram/userseq.console /ram/history.console 2>&1"):
            print(f"\n$ {c}\n{t1.cmd(c, 10)}", flush=True)
        return 0
    finally:
        try:
            q.terminate(); q.wait(timeout=5)
        except Exception:
            q.kill()
        if t1:
            try: t1.s.close()
            except Exception: pass


if __name__ == "__main__":
    sys.exit(main())
