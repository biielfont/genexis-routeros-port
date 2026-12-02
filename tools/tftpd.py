#!/usr/bin/env python3
"""Sirve out/ por TFTP sin tocar el puerto serie.

Para cuando COM4 lo tiene el usuario en PuTTY: solo hace falta el TFTP para
que U-Boot descargue uImage-563.

    python -u tools/tftpd.py
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tftplib  # noqa: E402

puerto = tftplib.start("out", out=lambda t: print(t, flush=True))
print(f"[tftp] escuchando en 0.0.0.0:{puerto}, sirviendo out/", flush=True)

while True:
    time.sleep(3600)
