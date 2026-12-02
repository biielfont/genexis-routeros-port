"""Login RouterOS por telnet root usando /dev/xcon0 -> pty del telnet."""

import re
import socket
import time

HOST, PORT = "192.168.1.2", 2323
IAC, DONT, DO, WONT, WILL = 255, 254, 253, 252, 251


def leer(s, seg=1.5):
    s.settimeout(0.2)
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
                s.sendall(resp)
        except socket.timeout:
            pass
    return out


def enviar(s, txt):
    for c in txt.encode():
        s.sendall(bytes([c]))
        time.sleep(0.04)


def main():
    s = socket.create_connection((HOST, PORT), 6)
    try:
        print("=== banner ===")
        print(leer(s, 1.5).decode("utf-8", "replace"))

        print("=== tty ===")
        enviar(s, "/bin/busybox tty\r")
        o = leer(s, 2).decode("utf-8", "replace")
        print(o)
        m = re.search(r"/dev/pts/(\d+)", o)
        n = m.group(1) if m else "0"
        print(f"[i] pty detectado: /dev/pts/{n}")

        print("=== enlazar /dev/xcon0 ===")
        enviar(s, f"/bin/busybox ln -sf /dev/pts/{n} /dev/xcon0\r")
        print(leer(s, 2).decode("utf-8", "replace"))
        enviar(s, "/bin/busybox ls -l /dev/xcon0\r")
        print(leer(s, 2).decode("utf-8", "replace"))

        print("=== /nova/bin/login con xcon0 ===")
        enviar(s, "/nova/bin/login\r")
        o = leer(s, 7).decode("utf-8", "replace")
        print(o)
        if "Login:" in o:
            enviar(s, "admin\r")
            o = leer(s, 4).decode("utf-8", "replace")
            print(o)
            if "assword" in o.lower():
                enviar(s, "\r")
                print(leer(s, 5).decode("utf-8", "replace"))
            print("=== /user set admin password=ed500 ===")
            enviar(s, '/user set admin password="ed500"\r')
            print(leer(s, 6).decode("utf-8", "replace"))
            print("=== /user print ===")
            enviar(s, "/user print\r")
            print(leer(s, 6).decode("utf-8", "replace"))
    finally:
        s.close()


if __name__ == "__main__":
    main()
