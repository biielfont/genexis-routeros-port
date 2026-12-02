# Evidencia: captura pasiva de la NIC Ethernet (2026-12-02)

## Qué es

`eth-passive.pcap` es una captura **pasiva** (sin enviar tráfico) de 3 minutos
en todas las interfaces del PC, hecha con `netsh trace` y convertida a pcap
con `etl2pcapng` 1.11.0. El objetivo era decidir con paquetes, y no con pings a
IPs supuestas, si la ED500 está viva en la red.

- **Ventana:** 2026-12-02 13:18:57 → 13:20:46 (108,4 s)
- **Tramas:** 17.015 (16.897 en la NIC física, `IfIndex 24`, 1 Gbps)
- **Resumen legible:** `eth-passive-summary.txt`

## Resultado

| Comprobación | Resultado |
|---|---|
| Tramas MNDP (descubrimiento MikroTik, UDP 5678) | **0** |
| Tramas con IP 192.168.1.1, 192.168.1.2, 192.168.88.1 u 88.161 | **0** |
| MACs con OUI de MikroTik | **0** |
| Tramas desde la NIC física | 16.897 de decenas de equipos de la LAN |

El puerto del PC está conectado a un **switch HP 1920-48G**
(`chassis 5c:8a:38:82:15:cf`, puerto `GigabitEthernet1/0/48`), según los
anuncios LLDP de la propia captura. En la misma LAN se anuncian cámaras AXIS,
teléfonos Grandstream y puntos de acceso Ubiquiti. Es decir: el enlace de
1 Gbps lo sostiene la infraestructura de la oficina, **no la ED500**.

La ED500 no emite nada: ni MNDP, ni ARP, ni DHCP, ni una sola trama con su
MAC. Esto es coherente con el barrido de consola (0 bytes en 115200/57600/
38400/9600 con las cuatro combinaciones de DTR/RTS).

## Cómo reproducir

```bash
# 1. Captura (requiere administrador; no cambia la configuración de red)
powershell -NoProfile -ExecutionPolicy Bypass -File passive_capture.ps1

# 2. ETL -> pcapng (herramienta oficial de Microsoft)
curl -fL -o tools/etl2pcapng.exe \
  https://github.com/microsoft/etl2pcapng/releases/latest/download/etl2pcapng.exe
tools/etl2pcapng.exe evidence/eth-passive.etl evidence/eth-passive.pcapng

# 3. Resumen por MAC/protocolo/LLDP y pcap clásico
python tools/analyze_capture.py evidence/eth-passive.pcapng

# 4. Verificar el pcap
python tools/analyze_capture.py evidence/eth-passive.pcap
```

`eth-passive.etl` y `eth-passive.pcapng` no se versionan (son intermedios y
pesan más); el pcap y el resumen sí.

## Nota sobre el cazador de consola

Mientras se hacía esta captura seguía armado `catch_final.py` (TFTP :69,
`uImage-563`, ventana de 4 h) sobre COM4. No se relanzó ni se reabrió el
puerto para la captura: son canales independientes.
