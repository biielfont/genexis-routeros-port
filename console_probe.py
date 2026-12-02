"""Sonda de consola para la ED500 en H71.

Abre COM4 una sola vez, intenta el login de admin con contrasena vacia,
fija admin/ed500 si hay prompt y consulta red/servicios. No reinicia.
"""

import time

import serial

PORT = "COM4"


def abrir():
    for i in range(5):
        try:
            return serial.Serial(PORT, 115200, timeout=0.15)
        except serial.SerialException as exc:
            print(f"[!] {PORT}: {exc}")
            time.sleep(2)
    raise SystemExit(1)


def leer(s, seg=2.0):
    fin = time.time() + seg
    out = b""
    while time.time() < fin:
        d = s.read(4096)
        if d:
            out += d
            print(d.decode("utf-8", "replace"), end="", flush=True)
    return out


def enviar(s, txt, pausa=0.08):
    for c in txt.encode():
        s.write(bytes([c]))
        time.sleep(pausa)


def main():
    s = abrir()
    try:
        print("=== estado inicial ===")
        leer(s, 1.5)
        s.write(b"\r")
        leer(s, 1.5)

        print("\n=== login admin (vacia) ===")
        enviar(s, "admin\r")
        r = leer(s, 3.0)
        if b"assword" in r.lower():
            enviar(s, "\r")
            r = leer(s, 4.0)
        print("\n=== prompt? ===", b"] >" in r or b"> " in r)

        # Si el login vacio no da shell, no insistir con comandos a ciegas.
        if b"] >" not in r and b"Login:" in r:
            print("\n[!] login vacio no dio shell")
            return

        print("\n=== fijar admin/ed500 ===")
        enviar(s, '/user set admin password="ed500"\r')
        leer(s, 4.0)

        for cmd in (
            "/user print",
            "/ip address print",
            "/interface print",
            "/ip service print",
            "/system resource print",
        ):
            print(f"\n=== {cmd} ===")
            enviar(s, cmd + "\r")
            leer(s, 5.0)
    finally:
        s.close()


if __name__ == "__main__":
    main()
