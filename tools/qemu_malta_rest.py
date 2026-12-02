#!/usr/bin/env python3
"""H82: REST 7.10 con admin vacio y admin/ed500 (autorun)."""
import base64
import http.client
import socket
import subprocess
import sys
import time

KERNEL = "/opt/ros-port/linux-5.6.3/vmlinux"
BB = "/bin/busybox"


def main():
    q = subprocess.Popen(
        ["qemu-system-mips", "-M", "malta", "-cpu", "24Kf", "-m", "256M",
         "-kernel", KERNEL, "-display", "none", "-serial", "stdio",
         "-serial", "telnet:127.0.0.1:4444,server,nowait",
         "-netdev", "user,id=n0,net=192.168.1.0/24,host=192.168.1.1,"
                    "hostfwd=tcp:127.0.0.1:18080-192.168.1.2:80",
         "-device", "e1000,netdev=n0", "-monitor", "none", "-no-reboot",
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
        if s:
            s.settimeout(0.2)
            time.sleep(2)
            s.sendall(("echo INI; %s ifconfig eth0 192.168.1.2 netmask "
                       "255.255.255.0 up; echo FIN\n" % BB).encode())
            time.sleep(5)
        time.sleep(45)
        for user, pw in (("admin", ""), ("admin", "ed500")):
            auth = "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()
            for path in ("/rest/system/resource", "/rest/system/identity",
                         "/rest/interface"):
                try:
                    c = http.client.HTTPConnection("127.0.0.1", 18080, timeout=10)
                    c.request("GET", path, headers={"Authorization": auth})
                    r = c.getresponse()
                    b = r.read(400)
                    print(f"[{user}:{pw!r}] {path} -> {r.status} {b[:180]!r}", flush=True)
                    c.close()
                except Exception as e:
                    print(f"[{user}:{pw!r}] {path} -> ERROR {e}", flush=True)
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
