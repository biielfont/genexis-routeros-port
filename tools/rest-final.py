#!/usr/bin/env python3
"""Espera la web del ED500 y saca los tres print por la REST de RouterOS."""
import base64
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.request

BASE = "http://192.168.1.2"
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
basic = "Basic " + base64.b64encode(b"admin:").decode()


def call(path, data=None, timeout=25):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(
        BASE + path, data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": basic})
    try:
        r = op.open(req, timeout=timeout)
        return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return 0, repr(e)


def esperar_web(seg=150):
    for i in range(seg):
        try:
            r = urllib.request.urlopen(BASE + "/", timeout=2)
            if r.status == 200:
                print("WEB OK t=%ds" % i, flush=True)
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1)
    return False


if not esperar_web():
    print("WEB no responde")
    sys.exit(1)

print("basic resource:", *call("/rest/system/resource"))
print("login:", *call("/rest/login", {"name": "admin", "password": ""}))
for path in ("/rest/system/license", "/rest/system/resource",
             "/rest/interface"):
    print("==== %s ====" % path, flush=True)
    print(*call(path))
