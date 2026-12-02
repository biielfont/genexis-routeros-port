"""Prueba WebFig a traves del puerto reenviado de QEMU (127.0.0.1:18080).

Hace GET de / y /webfig/, y prueba el login del jsproxy con admin/ed500 y
con contrasena vacia. Pensado para ejecutarse dentro de WSL, donde vive
QEMU, aunque tambien funciona desde Windows porque el puerto se reenvia.

    python3 tools/qemu_webfig_probe.py [puerto]
"""

import http.client
import json
import sys
import time

HOST = "127.0.0.1"


def get(port, path, headers=None, timeout=6):
    c = http.client.HTTPConnection(HOST, port, timeout=timeout)
    c.request("GET", path, headers=headers or {})
    r = c.getresponse()
    body = r.read(3000)
    hdrs = dict(r.getheaders())
    c.close()
    return r.status, hdrs, body


def post_json(port, path, obj, cookie=None, timeout=8):
    c = http.client.HTTPConnection(HOST, port, timeout=timeout)
    h = {"Content-Type": "application/json"}
    if cookie:
        h["Cookie"] = cookie
    c.request("POST", path, json.dumps(obj), h)
    r = c.getresponse()
    body = r.read(2000)
    hdrs = dict(r.getheaders())
    c.close()
    return r.status, hdrs, body


def main(port=18080):
    port = int(port)
    ok = False
    for i in range(30):
        try:
            st, hdrs, body = get(port, "/")
            print(f"[{i}] GET / -> {st} {hdrs.get('Content-Type')} {body[:120]!r}", flush=True)
            ok = True
            break
        except OSError as e:
            print(f"[{i}] sin respuesta: {e}", flush=True)
            time.sleep(5)
    if not ok:
        print("WebFig no responde en el puerto reenviado")
        return 2

    for path in ("/webfig/", "/webfig"):
        try:
            st, hdrs, body = get(port, path)
            print(f"GET {path} -> {st} {hdrs.get('Content-Type')} {len(body)} bytes", flush=True)
            txt = body.decode("utf-8", "replace")
            for k in ("webfig", "RouterOS", "jsproxy", "login"):
                if k.lower() in txt.lower():
                    print(f"   contiene {k!r}: si", flush=True)
        except OSError as e:
            print(f"GET {path} -> ERROR {e}", flush=True)

    for clave in ("ed500", ""):
        et = clave or "vacia"
        for obj in ({"command": "login", "username": "admin", "password": clave},
                    {"command": "login", "name": "admin", "password": clave}):
            try:
                st, hdrs, body = post_json(port, "/jsproxy", obj)
                print(f"POST /jsproxy {et} {list(obj)[1]} -> {st} "
                      f"cookie={hdrs.get('Set-Cookie')} body={body[:200]!r}", flush=True)
            except OSError as e:
                print(f"POST /jsproxy {et} -> ERROR {e}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
