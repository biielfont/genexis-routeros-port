"""Analiza la captura pasiva pcapng y produce un resumen legible.

Lee el pcapng que genera etl2pcapng a partir del ETL de `netsh trace`,
separa por interfaz, cuenta MACs y protocolos, descodifica LLDP/CDP para
identificar el equipo del otro extremo del cable, y escribe:
  - evidence/eth-passive.pcap   (pcap clasico, timestamps)
  - evidence/eth-passive-summary.txt

No necesita dependencias: parsea pcapng a mano.
"""

import collections
import datetime
import struct
import sys

PC_MAC = "f0:79:59:63:39:29"
# etl2pcapng numera las interfaces en el orden en que las encuentra y lo
# imprime por consola: ID 0 = IfIndex 24, ID 1 = IfIndex 29, ID 2 = IfIndex 46.
IF_NAMES = {0: "Ethernet ifIndex 24 (NIC fisica 1 Gbps)",
            1: "vEthernet Default Switch ifIndex 29",
            2: "miniport ifIndex 46"}

# IPs que interesan para el ED500
ED500_IPS = {"192.168.1.1", "192.168.1.2", "192.168.88.1", "192.168.88.161"}

MIKROTIK_OUI = {
    "00:0c:42", "08:55:31", "18:fd:74", "2c:c8:1b", "48:8f:5a", "4c:5e:0c",
    "64:d1:54", "6c:3b:6b", "74:4d:28", "78:9a:18", "7c:4c:26", "b8:69:f4",
    "cc:2d:e0", "dc:2c:6e", "e4:8d:8c", "44:d9:e7", "f4:1e:57",
}


def read_pcapng(path):
    data = open(path, "rb").read()
    off, endian = 0, "<"
    interfaces, packets = [], []
    while off + 12 <= len(data):
        btype = struct.unpack_from(endian + "I", data, off)[0]
        if btype == 0x0A0D0D0A:
            magic = data[off + 8:off + 12]
            endian = "<" if magic == b"\x4d\x3c\x2b\x1a" else ">"
            blen = struct.unpack_from(endian + "I", data, off + 4)[0]
            interfaces = []
            off += blen
            continue
        blen = struct.unpack_from(endian + "I", data, off + 4)[0]
        if blen < 12 or off + blen > len(data):
            break
        if btype == 1:
            linktype = struct.unpack_from(endian + "H", data, off + 8)[0]
            tsresol = 6
            p, end = off + 16, off + blen - 4
            while p + 4 <= end:
                code, ln = struct.unpack_from(endian + "HH", data, p)
                p += 4
                if code == 0:
                    break
                if code == 9 and ln >= 1:
                    v = data[p]
                    tsresol = -(v & 0x7F) if v & 0x80 else (v & 0x7F)
                p += (ln + 3) // 4 * 4
            interfaces.append({"linktype": linktype, "tsresol": tsresol})
        elif btype == 6:
            ifid, tsh, tsl, caplen, _ = struct.unpack_from(endian + "IIIII", data, off + 8)
            pkt = data[off + 28: off + 28 + caplen]
            ts = float((tsh << 32) | tsl)
            res = interfaces[ifid]["tsresol"] if ifid < len(interfaces) else 6
            ts = ts / (10 ** res) if res >= 0 else ts / (2 ** (-res))
            packets.append((ifid, ts, pkt))
        off += blen
    return interfaces, packets


def mac(b):
    return ":".join("%02x" % x for x in b)


def clean(s):
    """Deja solo caracteres imprimibles: los puertos LLDP a veces son binarios."""
    return "".join(c for c in s if 32 <= ord(c) < 127)


def mac_vendor_known(m):
    known = {
        "00:0c:29": "VMware", "00:50:56": "VMware", "f0:79:59": "PC (Realtek?)",
        "18:c0:4d": "GIGA-BYTE", "50:eb:f6": "ASUSTek", "b8:69:f4": "MikroTik?",
        "0c:9d:92": "ASUSTek", "3c:7c:3f": "ASUSTek", "a8:a1:59": "ASUSTek",
        "70:4d:7b": "ASUSTek", "08:bf:b8": "ASUSTek", "2c:56:dc": "ASUSTek",
        "9c:05:d6": "KPN?", "d8:5e:d3": "AzureWave?", "60:cf:84": "?" ,
        "10:7c:61": "?" , "58:11:22": "?" , "e0:d5:5e": "?" , "48:21:0b": "?",
        "bc:24:11": "?" , "34:5a:60": "?" , "5c:8a:38": "?" , "18:31:bf": "?",
        "00:00:c0": "Western Digital?", "fc:ec:da": "Ubiquiti", "70:4d:7b": "ASUSTek",
        "10:e7:c6": "?" , "a8:5e:45": "?" , "b4:22:00": "?" , "04:d9:f5": "?",
        "44:25:38": "?" , "30:5a:3a": "?" , "3c:2a:f4": "?" , "50:fe:0c": "?",
        "70:10:6f": "?" , "04:32:01": "?" , "08:bf:b8": "ASUSTek",
    }
    return known.get(m[:8], "")


def decode_lldp(pkt, off):
    """Descodifica TLVs LLDP a partir del offset indicado."""
    out = {}
    p = off
    while p + 2 <= len(pkt):
        hdr = struct.unpack_from("!H", pkt, p)[0]
        p += 2
        t, ln = (hdr >> 9) & 0x7F, hdr & 0x1FF
        if t == 0 or p + ln > len(pkt):
            break
        val = pkt[p:p + ln]
        p += ln
        if t == 1 and ln >= 2:  # chassis id
            out["chassis"] = mac(val[1:7]) if val[0] == 4 else val[1:].hex()
        elif t == 2 and ln >= 2:  # port id
            txt = clean(val[1:].decode("latin-1"))
            out["port"] = txt if txt else val[1:].hex()
        elif t == 4:
            out["port_desc"] = clean(val.decode("latin-1")).strip()
        elif t == 5:
            out["sysname"] = clean(val.decode("latin-1")).strip()
        elif t == 6:
            out["sysdesc"] = clean(val.decode("latin-1")).strip()
        elif t == 7 and ln >= 4:
            out["caps"] = struct.unpack_from("!I", val)[0]
        elif t == 8 and ln >= 2:
            subtype, alen = val[0], val[1]
            if subtype == 1 and alen == 4:
                out["mgmt_ip"] = ".".join(str(x) for x in val[2:6])
    return out


def decode_cdp(pkt, off):
    """CDP: tras SNAP (aa aa 03 00 00 0c 20 00)."""
    out = {}
    p = off + 8
    if p + 4 > len(pkt):
        return out
    p += 4  # version, ttl, checksum
    while p + 4 <= len(pkt):
        t, ln = struct.unpack_from("!HH", pkt, p)
        if ln < 4 or p + ln > len(pkt):
            break
        val = pkt[p + 4:p + ln]
        if t == 1:
            out["sysname"] = clean(val.decode("latin-1")).strip()
        elif t == 3:
            out["port"] = clean(val.decode("latin-1")).strip()
        elif t == 5:
            out["sysdesc"] = clean(val.decode("latin-1")).strip()
        elif t == 6:
            out["platform"] = clean(val.decode("latin-1")).strip()
        p += ln
    return out


def decode(pkt):
    """Devuelve dict con dst, src, ethertype e info de la trama."""
    if len(pkt) < 14:
        return None
    dst, src = mac(pkt[0:6]), mac(pkt[6:12])
    et = struct.unpack_from("!H", pkt, 12)[0]
    off = 14
    while et in (0x8100, 0x88A8) and len(pkt) >= off + 4:
        et = struct.unpack_from("!H", pkt, off + 2)[0]
        off += 4
    info = {}
    if et == 0x0806 and len(pkt) >= off + 28:
        op = struct.unpack_from("!H", pkt, off + 6)[0]
        sha = mac(pkt[off + 8:off + 14])
        spa = ".".join(str(x) for x in pkt[off + 14:off + 18])
        tpa = ".".join(str(x) for x in pkt[off + 24:off + 28])
        info = {"proto": "ARP", "arp": (sha, spa, tpa),
                "detail": f"op={op} {spa} -> {tpa}"}
    elif et == 0x0800 and len(pkt) >= off + 20:
        ihl = (pkt[off] & 0x0F) * 4
        proto = pkt[off + 9]
        ip_src = ".".join(str(x) for x in pkt[off + 12:off + 16])
        ip_dst = ".".join(str(x) for x in pkt[off + 16:off + 20])
        l4 = off + ihl
        name = {1: "ICMP", 6: "TCP", 17: "UDP", 2: "IGMP"}.get(proto, f"IP/{proto}")
        sport = dport = None
        if proto in (6, 17) and len(pkt) >= l4 + 4:
            sport, dport = struct.unpack_from("!HH", pkt, l4)
            if proto == 17:
                if {sport, dport} & {67, 68}:
                    name = "DHCP"
                elif 5678 in (sport, dport):
                    name = "MNDP"
                elif {sport, dport} & {137, 138}:
                    name = "NetBIOS"
                elif 1900 in (sport, dport):
                    name = "SSDP"
                elif 5353 in (sport, dport):
                    name = "mDNS"
                elif 3702 in (sport, dport):
                    name = "WS-Discovery"
            else:
                if 8291 in (sport, dport):
                    name = "Winbox"
                elif 22 in (sport, dport):
                    name = "SSH"
                elif 23 in (sport, dport):
                    name = "Telnet"
        info = {"proto": name, "ip": (ip_src, ip_dst),
                "detail": f"{ip_src}:{sport} -> {ip_dst}:{dport}" if sport else f"{ip_src} -> {ip_dst}"}
    elif et == 0x86DD:
        info = {"proto": "IPv6", "detail": ""}
    elif et == 0x88CC:
        info = {"proto": "LLDP", "detail": "", "lldp": decode_lldp(pkt, off)}
    elif et <= 1500:
        llc = pkt[off:off + 3]
        if llc[:1] == b"\x42":
            info = {"proto": "STP", "detail": ""}
        elif llc[:3] == b"\xaa\xaa\x03":
            oui = pkt[off + 3:off + 6]
            if oui == b"\x00\x00\x0c":
                info = {"proto": "CDP", "detail": "", "cdp": decode_cdp(pkt, off)}
            else:
                info = {"proto": "SNAP", "detail": ""}
        else:
            info = {"proto": "802.3", "detail": ""}
    else:
        info = {"proto": f"ethertype 0x{et:04x}", "detail": ""}
    return {"dst": dst, "src": src, "et": et, "info": info}


def write_pcap(path, packets):
    with open(path, "wb") as f:
        f.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
        n = 0
        for _ifid, ts, pkt in packets:
            sec = int(ts)
            usec = int(round((ts - sec) * 1e6))
            if usec >= 1000000:
                sec, usec = sec + 1, usec - 1000000
            f.write(struct.pack("<IIII", sec, usec, len(pkt), len(pkt)))
            f.write(pkt)
            n += 1
    return n


def main(path="evidence/eth-passive.pcapng"):
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:  # noqa: BLE001
        pass
    interfaces, packets = read_pcapng(path)
    if not packets:
        print("no hay tramas en", path)
        return 1
    t0 = min(p[1] for p in packets)
    t1 = max(p[1] for p in packets)

    per_if = collections.Counter(p[0] for p in packets)
    per_if_mac = collections.defaultdict(collections.Counter)
    per_if_proto = collections.defaultdict(collections.Counter)
    arp_events = []
    ip_pairs = collections.Counter()
    mikrotik = collections.Counter()
    neighbors = {}
    ed500_frames = []
    mndp = 0

    for ifid, ts, pkt in packets:
        d = decode(pkt)
        if not d:
            continue
        src, dst, info = d["src"], d["dst"], d["info"]
        per_if_mac[ifid][src] += 1
        per_if_proto[ifid][info["proto"]] += 1
        if info["proto"] == "MNDP":
            mndp += 1
        if info.get("arp"):
            arp_events.append((ifid, ts, info["arp"]))
        if info.get("ip"):
            ip_pairs[(info["ip"][0], info["ip"][1], info["proto"])] += 1
            if set(info["ip"]) & ED500_IPS:
                ed500_frames.append((ts, info["ip"][0], info["ip"][1], info["proto"], src))
        if src[:8] in MIKROTIK_OUI or dst[:8] in MIKROTIK_OUI:
            mikrotik[src if src[:8] in MIKROTIK_OUI else dst] += 1
        for key, proto in (("lldp", "LLDP"), ("cdp", "CDP")):
            if info.get(key):
                nd = info[key]
                name = nd.get("sysname") or nd.get("platform") or "?"
                ident = (proto, name, nd.get("chassis", ""), nd.get("port", ""))
                if ident not in neighbors:
                    neighbors[ident] = dict(nd, src=src, ts=ts)

    def ts2s(t):
        return datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S")

    lines = []
    add = lines.append
    add("CAPTURA PASIVA NIC ETHERNET - evidencia")
    add("=" * 66)
    add(f"fichero pcap: evidence/eth-passive.pcap")
    add(f"ventana: {ts2s(t0)} -> {ts2s(t1)}  ({t1 - t0:.1f} s)")
    add(f"tramas totales: {len(packets)}")
    add("")
    add("TRAMAS POR INTERFAZ")
    for ifid in sorted(per_if):
        add(f"  {IF_NAMES.get(ifid, 'ID ' + str(ifid))}: {per_if[ifid]}")
    add("")
    add("MAC ORIGEN EN LA NIC FISICA")
    for m, c in per_if_mac[0].most_common(40):
        tag = "  <-- PC" if m == PC_MAC else (f"  [{mac_vendor_known(m)}]" if mac_vendor_known(m) else "")
        add(f"  {m}  {c:6d}{tag}")
    add("")
    add("PROTOCOLOS EN LA NIC FISICA")
    for p, c in per_if_proto[0].most_common(30):
        add(f"  {p:14s} {c:6d}")
    add("")
    add("DISPOSITIVOS QUE SE ANUNCIAN (LLDP/CDP) - quien esta al otro lado")
    if neighbors:
        for (proto, name, chassis, port), nd in neighbors.items():
            add(f"  [{proto}] {name}")
            if nd.get("chassis"):
                add(f"      chassis: {nd['chassis']}")
            if nd.get("port"):
                add(f"      puerto: {nd['port']}")
            if nd.get("port_desc"):
                add(f"      puerto desc: {nd['port_desc']}")
            if nd.get("platform"):
                add(f"      plataforma: {nd['platform']}")
            if nd.get("sysdesc"):
                add(f"      descripcion: {nd['sysdesc'][:200]}")
            if nd.get("mgmt_ip"):
                add(f"      mgmt ip: {nd['mgmt_ip']}")
    else:
        add("  (ninguno)")
    add("")
    add("ARP VISTO (MAC emisora, IP emisora -> IP consultada)")
    seen = set()
    for _ifid, ts, (sha, spa, tpa) in arp_events:
        key = (sha, spa, tpa)
        if key in seen:
            continue
        seen.add(key)
        add(f"  {ts2s(ts)}  {sha}  {spa} -> {tpa}")
    if not seen:
        add("  (ninguno)")
    add("")
    add("PARES IP MAS FRECUENTES")
    for (s, dd, p), c in ip_pairs.most_common(40):
        add(f"  {s} -> {dd}  {p}  {c}")
    add("")
    add("TRAFICO HACIA/DESDE LAS IPs DEL ED500 (1.1, 1.2, 88.1, 88.161)")
    if ed500_frames:
        for ts, s, dd, p, src in ed500_frames[:50]:
            add(f"  {ts2s(ts)}  {s} -> {dd}  {p}  (MAC {src})")
    else:
        add("  (NINGUNO)")
    add("")
    add("MNDP (descubrimiento MikroTik, UDP 5678)")
    add(f"  tramas: {mndp}")
    add("")
    add("COINCIDENCIAS CON OUI MIKROTIK")
    if mikrotik:
        for m, c in mikrotik.most_common(10):
            add(f"  {m}  {c}")
    else:
        add("  (ninguna)")
    add("")
    add("CONCLUSION")
    if mikrotik or mndp or ed500_frames:
        add("  Hay indicios de un dispositivo MikroTik/ED500 en la captura.")
    else:
        add("  En toda la ventana no aparece ni una sola trama de un dispositivo")
        add("  MikroTik ni del ED500: sin MNDP, sin ARP ni IP de 192.168.1.2/88.1.")
        add("  El enlace de 1 Gbps lo sostiene la infraestructura de la LAN")
        add("  (switch, segun los anuncios LLDP/CDP de arriba), no la placa.")

    txt = "\n".join(lines) + "\n"
    open("evidence/eth-passive-summary.txt", "w", encoding="utf-8").write(txt)
    print(txt)

    n = write_pcap("evidence/eth-passive.pcap", packets)
    print(f"pcap escrito: evidence/eth-passive.pcap ({n} tramas)")
    return 0


def verify_pcap(path):
    """Comprueba cabecera y numero de registros de un pcap clasico."""
    d = open(path, "rb").read()
    magic, vmaj, vmin, _z, _s, _snap, link = struct.unpack_from("<IHHiIII", d, 0)
    off, n, first, last = 24, 0, None, None
    while off + 16 <= len(d):
        sec, usec, caplen, _orig = struct.unpack_from("<IIII", d, off)
        off += 16 + caplen
        n += 1
        if first is None:
            first = sec + usec / 1e6
        last = sec + usec / 1e6
    print(f"{path}: magic=0x{magic:08x} v{vmaj}.{vmin} linktype={link} "
          f"tramas={n} bytes={len(d)}")
    print(f"  desde {datetime.datetime.fromtimestamp(first)} "
          f"hasta {datetime.datetime.fromtimestamp(last)}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1].endswith(".pcap"):
        sys.exit(verify_pcap(sys.argv[1]))
    sys.exit(main(*sys.argv[1:]))
