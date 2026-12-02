#!/usr/bin/env python3
"""H67: saca los tres print por la REST API de RouterOS (www /rest).

La WebFig carga sus assets del squashfs y se queda a medias; la REST es
dinamica y va por el mismo www.  Login admin/vacia (el binario `login` de
H52 aceptaba la vacia) y tres GET.
"""
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.request

BASE = "http://192.168.1.2/rest"
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))


def call(path, data=None, timeout=10):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(
        BASE + path, data=body,
        headers={"Content-Type": "application/json"})
    try:
        r = op.open(req, timeout=timeout)
        return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return 0, repr(e)


def esperar_web(seg=40):
    for i in range(seg):
        try:
            r = urllib.request.urlopen("http://192.168.1.2/", timeout=2)
            if r.status == 200:
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1)
    return False


if not esperar_web():
    print("WEB no responde")
    sys.exit(1)

print("login:", *call("/login", {"name": "admin", "password": ""}))
for path in ("/system/license", "/system/resource", "/interface"):
    print("==== %s ====" % path)
    print(*call(path))
