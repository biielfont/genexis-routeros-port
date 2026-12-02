#!/usr/bin/env python3
"""H78: login por HTTP/REST/API en 7.10 sin pasar por el parser de consola."""
import base64
import http.client
import socket
import subprocess
import sys
import time

KERNEL = "/opt/ros-port/linux-5.6.3/vmlinux"
BB = "/bin/busybox"
QEMU = ["qemu-system-mips", "-M", "malta", "-cpu", "24Kf", "-m", "256M",
        "-kernel", KERNEL, "-display", "none", "-serial", "stdio",
        "-serial", "telnet:127.0.0.1:4444,server,nowait",
        "-netdev", "user,id=n0,net=192.168.1.0/24,host=192.168.1.1,"
                   "hostfwd=tcp:127.0.0.1:18080-192.168.1.2:80,"
                   "hostfwd=tcp:127.0.0.1:18728-192.168.1.2:8728",
        "-device", "e1000,netdev=n0",
        "-monitor", "none", "-no-reboot",
        "-append", "console=ttyS0 panic=1"]


def strip(d):
    o = bytearray(); i = 0
    while i < len(d):
        if d[i] == 0xFF and i + 1 < len(d):
            i += 3 if d[i + 1] in (251, 252, 253, 254) else 2
            continue
        o.append(d[i]); i += 1
    return bytes(o)


def main():
    q = subprocess.Popen(QEMU, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, bufsize=0)
    s = None
    try:
        for _ in range(40):
            try:
                s = socket.create_connection(("127.0.0.1", 4444), 1)
                break
            except OSError:
                time.sleep(0.5)
        if not s:
            print("[!] sin ttyS1")
            return 2
        s.settimeout(0.2)
        buf = b""
        t0 = time.time()
        while time.time() - t0 < 60:
            try:
                buf += strip(s.recv(4096))
            except socket.timeout:
                pass
            if b"#" in buf:
                break
        print("[ttyS1] shell:", b"#" in buf, flush=True)
        for c in (f"{BB} ifconfig -a",
                  f"{BB} ifconfig eth0 192.168.1.2 netmask 255.255.255.0 up",
                  f"{BB} ifconfig eth0",
                  f"{BB} cat /proc/net/tcp",
                  f"{BB} ps | {BB} grep www"):
            s.sendall(("echo INI; %s; echo FIN\n" % c).encode())
            time.sleep(1.5)
        t0 = time.time()
        buf = b""
        while time.time() - t0 < 4:
            try:
                buf += strip(s.recv(4096))
            except socket.timeout:
                pass
        print(buf.decode("utf-8", "replace")[-4000:], flush=True)

        print("[i] esperando login de consola (solo para saber que arranco)", flush=True)
        t0 = time.time()
        while time.time() - t0 < 120:
            time.sleep(1)
            # no leemos ttyS0 aqui; el kernel ya esta arriba
            if time.time() - t0 > 45:
                break

        auth = "Basic " + base64.b64encode(b"admin:").decode()
        for path in ("/rest/system/resource", "/rest/system/identity", "/"):
            try:
                c = http.client.HTTPConnection("127.0.0.1", 18080, timeout=8)
                c.request("GET", path, headers={"Authorization": auth})
                r = c.getresponse()
                body = r.read(600)
                print(f"[HTTP] {path} -> {r.status} {r.reason} {body[:300]!r}", flush=True)
                c.close()
            except Exception as e:
                print(f"[HTTP] {path} -> ERROR {e}", flush=True)

        try:
            a = socket.create_connection(("127.0.0.1", 18728), 8)
            a.settimeout(5)
            a.sendall(b"/login\n=name=admin\n=password=\n")
            time.sleep(2)
            print("[API] respuesta:", a.recv(4096), flush=True)
            a.close()
        except Exception as e:
            print("[API] ERROR", e, flush=True)
        return 0
    finally:
        try:
            q.terminate(); q.wait(timeout=5)
        except Exception:
            q.kill()
        if s:
            s.close()


if __name__ == "__main__":
    sys.exit(main())
