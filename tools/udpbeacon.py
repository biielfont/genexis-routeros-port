#!/usr/bin/env python3
"""Escucha el beacon UDP del ED500 (puerto 9999) y lo anota en logs/udp.log.

La placa lo manda desde liveshell cada 15 s con `ifconfig -a`: sirve para
saber si la red funciona aunque el serie y el telnet no lleguen.

    python -u tools/udpbeacon.py
"""

import os
import socket
import time

os.makedirs("logs", exist_ok=True)
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.bind(("0.0.0.0", 9999))
print("[udp] escuchando en 0.0.0.0:9999", flush=True)

with open("logs/udp.log", "ab") as f:
    while True:
        datos, origen = s.recvfrom(65535)
        f.write(f"\n### {time.strftime('%H:%M:%S')} {origen[0]}:{origen[1]} ###\n".encode())
        f.write(datos + b"\n")
        f.flush()
        print(f"[udp] {origen[0]}:{origen[1]} {len(datos)} B", flush=True)
