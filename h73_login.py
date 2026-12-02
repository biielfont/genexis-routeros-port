"""Entra por telnet root 2323, abre el login real de RouterOS y fija
admin/ed500. Pensado para H73, donde el telnet usa /bin/rootshell.
"""

import socket
import time

HOST, PORT = "192.168.1.2", 2323
IAC, DONT, DO, WONT, WILL = 255, 254, 253, 252, 251


def conectar():
    for i in range(40):
        try:
            s = socket.create_connection((HOST, PORT), 3)
            s.settimeout(0.2)
            return s
        except OSError:
            time.sleep(1)
    raise SystemExit("telnet 2323 no responde")


def leer(s, seg=1.5):
    fin = time.time() + seg
    out = b""
    while time.time() < fin:
        try:
            d = s.recv(4096)
            if not d:
                break
            out += d
            i = 0
            resp = b""
            while i < len(d):
                if d[i] == IAC and i + 2 < len(d):
                    cmd, opt = d[i + 1], d[i + 2]
                    if cmd == DO:
                        resp += bytes([IAC, WONT, opt])
                    elif cmd == WILL:
                        resp += bytes([IAC, DONT, opt])
                    i += 3
                else:
                    i += 1
            if resp:
                try:
                    s.sendall(resp)
                except OSError:
                    pass
        except socket.timeout:
            pass
    return out


def enviar(s, txt, pausa=0.05):
    for c in txt.encode():
        s.sendall(bytes([c]))
        time.sleep(pausa)


def esperar(s, needle, seg=8):
    fin = time.time() + seg
    out = b""
    while time.time() < fin:
        out += leer(s, 0.4)
        if needle.lower() in out.lower():
            break
    return out


def main():
    s = conectar()
    print("=== banner ===")
    print(leer(s, 1.5).decode("utf-8", "replace"))

    print("=== abriendo /nova/bin/login ===")
    enviar(s, "/nova/bin/login\r")
    o = esperar(s, b"login:", 15)
    print(o.decode("utf-8", "replace"))
    if b"login:" not in o.lower():
        print("[!] no aparecio el login de RouterOS")
        return

    enviar(s, "admin\r")
    o = esperar(s, b"assword", 8)
    print(o.decode("utf-8", "replace"))
    if b"assword" in o.lower():
        enviar(s, "\r")
        print(leer(s, 4).decode("utf-8", "replace"))

    print("=== fijando admin/ed500 ===")
    enviar(s, '/user set admin password="ed500"\r')
    print(leer(s, 5).decode("utf-8", "replace"))

    print("=== /user print ===")
    enviar(s, "/user print\r")
    print(leer(s, 6).decode("utf-8", "replace"))

    print("=== /system identity print ===")
    enviar(s, "/system identity print\r")
    print(leer(s, 6).decode("utf-8", "replace"))
    s.close()


if __name__ == "__main__":
    main()
