"""Busca la ED500 en las subredes del Ethernet y confirma si es RouterOS."""

import concurrent.futures
import socket
import urllib.request

HOSTS = ["192.168.88.1"] + ["192.168.1." + str(i) for i in range(1, 255)]
for red in ("192.168.30.", "192.168.31."):
    HOSTS += [red + str(i) for i in range(1, 255)]
PORTS = (80, 8080, 2323)


def probar(host):
    abiertos = []
    for p in PORTS:
        s = socket.socket()
        s.settimeout(0.25)
        try:
            if s.connect_ex((host, p)) == 0:
                abiertos.append(p)
        finally:
            s.close()
    if not abiertos:
        return None
    titulo = ""
    if 80 in abiertos:
        try:
            with urllib.request.urlopen(f"http://{host}/", timeout=1.5) as r:
                cuerpo = r.read(3000).decode("utf-8", "replace")
                titulo = (r.headers.get("Server", "") + " " + cuerpo[:120]).replace("\n", " ")
        except Exception as e:
            titulo = f"http-error {e}"
    return host, abiertos, titulo


def main():
    with concurrent.futures.ThreadPoolExecutor(max_workers=80) as ex:
        for r in ex.map(probar, HOSTS):
            if r:
                print(r, flush=True)


if __name__ == "__main__":
    main()
