#!/usr/bin/env python3
"""H79: WebFig 7.10 con admin vacio; guarda el HTML y prueba /login y /jsproxy."""
import base64
import http.client
import socket
import subprocess
import sys
import time
import urllib.parse

KERNEL = "/opt/ros-port/linux-5.6.3/vmlinux"
BB = "/bin/busybox"
OUT = "/opt/ros-port/webfig710.html"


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
            time.sleep(6)
        time.sleep(40)
        c = http.client.HTTPConnection("127.0.0.1", 18080, timeout=8)
        c.request("GET", "/")
        r = c.getresponse()
        body = r.read()
        open(OUT, "wb").write(body)
        print("[GET /]", r.status, len(body), "bytes", flush=True)
        txt = body.decode("utf-8", "replace")
        import re
        for pat in (r"<form[^>]*>", r"login", r"jsproxy", r"password", r"action="):
            hits = re.findall(r".{0,80}" + pat + r".{0,120}", txt, re.I)
            print(f"--- {pat} ({len(hits)}) ---")
            for h in hits[:6]:
                print(h.replace("\n", " ")[:220])
        c.close()

        for name, path, data in (
            ("form-vacia", "/login", "username=admin&password=&dst=/"),
            ("form-ed500", "/login", "username=admin&password=ed500&dst=/"),
            ("json-vacia", "/jsproxy", '{"command":"login","username":"admin","password":""}'),
            ("json-ed500", "/jsproxy", '{"command":"login","username":"admin","password":"ed500"}'),
        ):
            try:
                c = http.client.HTTPConnection("127.0.0.1", 18080, timeout=8)
                headers = {"Content-Type": "application/x-www-form-urlencoded"}
                if path == "/jsproxy":
                    headers = {"Content-Type": "application/json"}
                c.request("POST", path, data, headers)
                r = c.getresponse()
                b = r.read(500)
                print(f"[{name}] {path} -> {r.status} {r.getheader('Set-Cookie')} {b[:200]!r}", flush=True)
                c.close()
            except Exception as e:
                print(f"[{name}] {path} -> ERROR {e}", flush=True)

        for path in ("/rest/system/resource", "/rest/ip/address"):
            for auth in (None, "Basic " + base64.b64encode(b"admin:").decode()):
                try:
                    c = http.client.HTTPConnection("127.0.0.1", 18080, timeout=6)
                    h = {"Authorization": auth} if auth else {}
                    c.request("GET", path, headers=h)
                    r = c.getresponse()
                    print(f"[rest] {path} auth={bool(auth)} -> {r.status} {r.read(200)!r}", flush=True)
                    c.close()
                except Exception as e:
                    print(f"[rest] {path} auth={bool(auth)} -> ERROR {e}", flush=True)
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
