"""Recupera la consola H74 por software: break SysRq + reboot del kernel.

El puerto debe estar libre.  Primero pide la ayuda de SysRq (h) para confirmar
que el kernel atiende el break; luego manda b para reiniciar.  No toca la
alimentacion ni la imagen.
"""

import time

import serial

PORT, BAUD = "COM4", 115200


def main():
    s = serial.Serial(PORT, BAUD, timeout=0.2)
    try:
        time.sleep(0.5)
        s.reset_input_buffer()
        print("=== sysrq h ===", flush=True)
        s.send_break(0.7)
        time.sleep(0.15)
        s.write(b"h")
        time.sleep(2.0)
        ayuda = s.read(8192)
        print(repr(ayuda), flush=True)
        print("=== sysrq b ===", flush=True)
        s.send_break(0.7)
        time.sleep(0.15)
        s.write(b"b")
        time.sleep(1.0)
        print(repr(s.read(4096)), flush=True)
    finally:
        s.close()


if __name__ == "__main__":
    main()
