#!/usr/bin/env python3
"""Verificacion estatica del uImage H69 (sin placa).

Comprueba el artefacto, no el log del build:
  - cabecera uImage (magic, CRC de cabecera y de datos, load/entry);
  - el DTB norrland.dtb esta embebido y mapea port@2/3/4 = ether1..3 y
    port@5 libre (lan1, el cable);
  - el initramfs cpio.gz esta embebido y contiene /bin/busybox, /init y
    /parser.fix;
  - /parser.fix tiene li v1,0xF3 en 0x4594e8 y los asserts en 0xF3;
  - /init es identico al init-initramfs.sh del repo y conserva el orden
    busybox -> parser -> flash.ko -> netup -> telnetd;
  - out/uImage-569 es una copia exacta.

Uso: python tools/verify-h69.py
"""
import gzip
import hashlib
import os
import re
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "out")
UIMG = os.path.join(OUT, "uImage-563")
UIMG_569 = os.path.join(OUT, "uImage-569")
DTB = os.path.join(OUT, "norrland-h69.dtb")
CPIO_GZ = os.path.join(OUT, "initramfs-h69.cpio.gz")
PARSER = os.path.join(OUT, "parser-h69.fix")
INIT_SRC = os.path.join(ROOT, "init-initramfs.sh")

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        fails.append(name)


def md5(data):
    return hashlib.md5(data).hexdigest()


def fdt_ports(dtb):
    """Devuelve {port@N: ros-name o None} del DTB."""
    (magic, totalsize, off_struct, off_strings, off_rsv,
     version, lastcomp, cpuid, size_strings, size_struct) = struct.unpack(
        ">10I", dtb[:40])
    if magic != 0xD00DFEED:
        raise ValueError("DTB sin magic")
    strings = dtb[off_strings:off_strings + size_strings]
    blk = dtb[off_struct:off_struct + size_struct]
    pos = 0
    stack = []
    ports = {}
    while pos + 4 <= len(blk):
        tok = struct.unpack(">I", blk[pos:pos + 4])[0]
        pos += 4
        if tok == 1:  # BEGIN_NODE
            end = blk.index(b"\0", pos)
            name = blk[pos:end].decode("ascii", "replace")
            pos = (end + 4) & ~3
            stack.append(name)
            if name.startswith("port@"):
                ports.setdefault(name, {})
        elif tok == 2:  # END_NODE
            stack.pop()
        elif tok == 3:  # PROP
            ln, nameoff = struct.unpack(">II", blk[pos:pos + 8])
            pos += 8
            val = blk[pos:pos + ln]
            pos = (pos + ln + 3) & ~3
            end = strings.index(b"\0", nameoff)
            prop = strings[nameoff:end].decode("ascii", "replace")
            if stack and stack[-1].startswith("port@"):
                ports[stack[-1]][prop] = val
        elif tok == 4:  # NOP
            pass
        elif tok == 9:  # END
            break
        else:
            raise ValueError("token FDT desconocido %d" % tok)
    out = {}
    for name, props in ports.items():
        raw = props.get("ros-name", b"")
        val = raw.split(b"\0")[0].decode("ascii", "replace")
        out[name] = val or None
    return out


def cpio_entries(data):
    pos = 0
    while pos + 110 <= len(data):
        hdr = data[pos:pos + 110]
        if hdr[:6] not in (b"070701", b"070702"):
            raise ValueError("cpio sin magic en %d" % pos)
        f = [int(hdr[6 + i * 8:6 + (i + 1) * 8], 16) for i in range(13)]
        mode, filesize, namesize = f[1], f[6], f[11]
        nstart = pos + 110
        name = data[nstart:nstart + namesize - 1].decode("utf-8", "replace")
        dstart = (nstart + namesize + 3) & ~3
        yield name, mode, data[dstart:dstart + filesize]
        pos = (dstart + filesize + 3) & ~3
        if name == "TRAILER!!!":
            break


def find_initramfs(payload):
    """Busca el cpio dentro del payload: gzip (imagen real) o raw."""
    for m in re.finditer(b"\x1f\x8b\x08", payload):
        try:
            d = zlib.decompressobj(16 + zlib.MAX_WBITS)
            out = d.decompress(payload[m.start():]) + d.flush()
        except zlib.error:
            continue
        if out[:6] in (b"070701", b"070702"):
            return m.start(), out
    for m in re.finditer(b"070701", payload):
        out = payload[m.start():]
        try:
            names = [n for n, _, _ in cpio_entries(out)]
        except Exception:
            continue
        if "init" in names and "bin/busybox" in names:
            return m.start(), out
    return -1, b""


def main():
    img = open(UIMG, "rb").read()
    hdr = img[:64]
    (magic, hcrc, stamp, size, load, ep, dcrc,
     os_, arch, typ, comp) = struct.unpack(">7I4B", hdr[:32])
    name = hdr[32:64].split(b"\0")[0].decode("ascii", "replace")
    payload = img[64:64 + size]

    check("uImage magic", magic == 0x27051956, hex(magic))
    check("uImage nombre", "Linux 5.6.3 ED500" in name, name)
    check("uImage load/entry", load == 0x80500000 and ep == 0x80500000,
          "load=%#x ep=%#x" % (load, ep))
    h = bytearray(hdr)
    h[4:8] = b"\0\0\0\0"
    check("uImage CRC cabecera", (zlib.crc32(h) & 0xffffffff) == hcrc)
    check("uImage CRC datos", (zlib.crc32(payload) & 0xffffffff) == dcrc)
    check("uImage tamano payload", len(payload) == size,
          "%d B" % len(payload))
    print("INFO uImage %d B  md5 %s" % (len(img), md5(img)))

    check("uImage-569 existe", os.path.exists(UIMG_569))
    if os.path.exists(UIMG_569):
        check("uImage-569 == uImage-563", md5(open(UIMG_569, "rb").read()) == md5(img))

    dtb = open(DTB, "rb").read()
    off = payload.find(dtb)
    check("DTB embebido en el uImage", off >= 0, "offset %#x" % off if off >= 0 else "no encontrado")
    ports = fdt_ports(dtb)
    check("DTB port@2 = ether1", ports.get("port@2") == "ether1", str(ports.get("port@2")))
    check("DTB port@3 = ether2", ports.get("port@3") == "ether2", str(ports.get("port@3")))
    check("DTB port@4 = ether3", ports.get("port@4") == "ether3", str(ports.get("port@4")))
    check("DTB port@5 libre (lan1)", ports.get("port@5") is None, str(ports.get("port@5")))
    check("DTB sin ether4", "ether4" not in ports.values(), str(ports))

    if os.path.exists(CPIO_GZ):
        gz = open(CPIO_GZ, "rb").read()
        off = payload.find(gz)
        check("initramfs cpio.gz embebido", off >= 0,
              "offset %#x" % off if off >= 0 else "no encontrado")
        cpio = gzip.decompress(gz)
    else:
        off, cpio = find_initramfs(payload)
        check("initramfs embebido en el uImage", off >= 0,
              "offset %#x" % off if off >= 0 else "no encontrado")
    cpio_src = os.path.join(OUT, "initramfs-h69.cpio")
    if os.path.exists(cpio_src) and cpio:
        check("cpio de la imagen == cpio del build",
              md5(cpio) == md5(open(cpio_src, "rb").read()),
              "img=%s build=%s" % (md5(cpio), md5(open(cpio_src, "rb").read())))
    entries = {}
    for n, mode, data in cpio_entries(cpio):
        entries[n[2:] if n.startswith("./") else n] = (mode, data)
    print("INFO cpio: %d entradas, %d B" % (len(entries), len(cpio)))
    check("cpio /init", "init" in entries)
    check("cpio /bin/busybox", "bin/busybox" in entries)
    check("cpio /parser.fix", "parser.fix" in entries)

    init = entries.get("init", (0, b""))[1]
    src = open(INIT_SRC, "rb").read()
    check("/init identico al fuente", md5(init) == md5(src),
          "img=%s src=%s" % (md5(init), md5(src)))

    busy = entries.get("bin/busybox", (0, b""))[1]
    check("busybox es ELF", busy[:4] == b"\x7fELF", busy[:4].hex())
    if busy[:4] == b"\x7fELF":
        endian = ">" if busy[5] == 2 else "<"
        machine = struct.unpack(endian + "H", busy[18:20])[0]
        check("busybox MIPS", machine == 8, "e_machine=%d" % machine)
    print("INFO busybox %d B  md5 %s" % (len(busy), md5(busy)))

    par = entries.get("parser.fix", (0, b""))[1]
    check("/parser.fix == out/parser-h69.fix",
          md5(par) == md5(open(PARSER, "rb").read()),
          "md5 %s" % md5(par))
    SINGLETON = 0x4594E8 - 0x400000
    check("parser singleton 0x4594e8 = 24 03 00 f3",
          par[SINGLETON:SINGLETON + 4] == bytes.fromhex("240300f3"),
          par[SINGLETON:SINGLETON + 4].hex())
    for va in (0x459528, 0x48EF44):
        o = va - 0x400000
        esperado = bytes.fromhex("240200f3") if va == 0x459528 else bytes.fromhex("240400f3")
        check("parser assert %#x = 0xF3" % va,
              par[o:o + 4] == esperado, par[o:o + 4].hex())
    print("INFO parser %d B  md5 %s" % (len(par), md5(par)))

    s = init.decode("utf-8", "replace")
    i_busy = s.find("cp /bin/busybox $R/bin/busybox")
    i_parser = s.find("H69: parser parcheado")
    i_chroot = s.find("chroot $R /bin/busybox sh -c")
    i_flash = s.find("flash.ko DESACTIVADO")
    i_netup = s.find("br0 no se pudo crear")
    i_telnet = s.find("telnetd -l /bin/sh -p 2323")
    check("init: busybox antes del chroot del parser",
          0 <= i_busy < i_parser < i_chroot,
          "busy=%d parser=%d chroot=%d" % (i_busy, i_parser, i_chroot))
    check("init: flash.ko condicional y netup/telnet despues",
          0 <= i_chroot < i_flash < i_netup < i_telnet,
          "chroot=%d flash=%d netup=%d telnet=%d" % (i_chroot, i_flash, i_netup, i_telnet))
    check("init: ROS_FLASHKO=0", "ROS_FLASHKO=0" in s)
    check("init: /bin/sh -> busybox", "ln -sf busybox $R/bin/sh" in s)
    check("init: parser bind a 60 s", "/bin/busybox sleep 60" in s)
    check("init: log parserbind sin /dev/null", "H69 parser bind rc=" in s)
    check("init: IP directa si br0 falla", 'log "br0 no se pudo crear; IP directa en $IF' in s)
    check("init: httpd 8080", "httpd -p 8080" in s)
    check("init: telnetd 2323", "telnetd -l /bin/sh -p 2323" in s)

    print()
    if fails:
        print("RESULTADO: FALLAN %d comprobaciones: %s" % (len(fails), ", ".join(fails)))
        return 1
    print("RESULTADO: TODAS LAS COMPROBACIONES PASAN")
    return 0


if __name__ == "__main__":
    sys.exit(main())
