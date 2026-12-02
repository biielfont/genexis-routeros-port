"""Login de consola COM4 en H73 (sin autorun) y fijado de admin/ed500."""

import time

import serial


def main():
    s = serial.Serial("COM4", 115200, timeout=0.2)
    try:
        def rd(seg=2.0):
            fin = time.time() + seg
            out = b""
            while time.time() < fin:
                d = s.read(4096)
                if d:
                    out += d
                    print(d.decode("utf-8", "replace"), end="", flush=True)
            return out

        def send(txt, pausa=0.05):
            for c in txt.encode():
                s.write(bytes([c]))
                time.sleep(pausa)

        print("=== despertar consola ===")
        send("\r")
        out = rd(1.5)
        if b"Login:" not in out:
            send("\r")
            out = rd(2.0)

        print("\n=== login admin / ed500 ===")
        send("admin\r")
        out = rd(2.0)
        if b"assword" in out.lower():
            send("ed500\r")
            out = rd(4.0)
        print("\n=== prompt? ===", b"] >" in out or b"> " in out)

        print("\n=== /user set admin password=ed500 ===")
        send('/user set admin password="ed500"\r')
        rd(4.0)

        print("\n=== /user print ===")
        send("/user print\r")
        rd(5.0)

        print("\n=== /system resource print ===")
        send("/system resource print\r")
        rd(6.0)
    finally:
        s.close()


if __name__ == "__main__":
    main()
