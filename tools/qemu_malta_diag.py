#!/usr/bin/env python3
"""Arranca Malta, conecta ttyS1 y ejecuta /bin/diag (store de usuarios)."""
import os
import socket
import subprocess
import sys
import time

KERNEL = "/opt/ros-port/linux-5.6.3/vmlinux"


def strip_telnet(data):
    out = bytearray()
    i = 0
    while i < len(data):
        if data[i] == 0xFF and i + 1 < len(data):
            i += 3 if data[i + 1] in (251, 252, 253, 254) else 2
            continue
        out.append(data[i])
        i += 1
    return bytes(out)


def main():
    q = subprocess.Popen(
        ["qemu-system-mips", "-M", "malta", "-cpu", "24Kf", "-m", "256M",
         "-kernel", KERNEL, "-display", "none", "-serial", "stdio",
         "-serial", "telnet:127.0.0.1:4444,server,nowait",
         "-monitor", "none", "-no-reboot",
         "-append", "console=ttyS0 panic=1"],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT, bufsize=0)
    s = None
    try:
        for _ in range(40):
            try:
                s = socket.create_connection(("127.0.0.1", 4444), 1)
                break
            except OSError:
                time.sleep(0.5)
        if s is None:
            print("[!] no conecte a ttyS1")
            return 2
        s.settimeout(0.2)
        buf = b""
        t0 = time.time()
        while time.time() - t0 < 150:
            try:
                d = s.recv(4096)
                if d:
                    buf += strip_telnet(d)
                    if b"#" in buf:
                        break
            except socket.timeout:
                pass
        print("[i] shell ttyS1 lista", flush=True)
        s.sendall(b"\nsh /bin/diag\n")
        t0 = time.time()
        while time.time() - t0 < 180:
            try:
                d = s.recv(4096)
                if d:
                    buf += strip_telnet(d)
                    if b"=== END ===" in buf:
                        break
            except socket.timeout:
                pass
        print(buf.decode("utf-8", "replace")[-14000:])
        return 0
    finally:
        try:
            q.terminate()
            q.wait(timeout=5)
        except Exception:
            q.kill()
        if s:
            s.close()


if __name__ == "__main__":
    sys.exit(main())
