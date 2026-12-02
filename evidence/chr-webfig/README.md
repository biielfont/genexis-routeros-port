# WebFig autenticado sobre RouterOS CHR 7.17 en QEMU

Evidencia generada el **2026-12-02** contra la imagen `chr-7.17.img` del
proyecto, arrancada con KVM y el puerto 80 del invitado reenviado a
`127.0.0.1:18080`.

## Arranque

```
qemu-system-x86_64 -enable-kvm -cpu host -m 512 -smp 2 -machine q35 \
  -drive file=/opt/ros-port/chr-7.17.img,format=raw,if=virtio \
  -netdev user,id=n0,hostfwd=tcp:127.0.0.1:18080-:80,hostfwd=tcp:127.0.0.1:18291-:8291 \
  -device e1000,netdev=n0 -display none -serial file:/opt/ros-port/chr-serial.log
```

Equivalente: `tools/run_chr_webfig.sh` (trabaja sobre una copia; el `.img` del
proyecto no se modifica). La serial muestra `MikroTik 7.17 (stable)` y
`MikroTik Login:`.

## 1. `GET /` con 200 y HTML de WebFig

```
curl -sS -D root.headers -o root.html http://127.0.0.1:18080/
```

- `root.headers`: `HTTP/1.1 200 OK`, `Content-Type: text/html`,
  `Content-Length: 1280`.
- `root.html`: pagina de login de WebFig (`<form id="login">`, campos Login y
  Password, logo y dock de MikroTik).

`GET /webfig/` tambien responde 200 (`webfig.headers`, `webfig.html`): es la
SPA de WebFig 7 (`master-e24161e0bd73.js`).

## 2. Sesion autenticada

- Login en la UI con `admin` y contrasena inicial vacia. RouterOS 7.17 obliga
  a cambiarla (`#System:Password.Change_Now`); se fijo **`ed500`** desde el
  propio formulario.
- Nuevo login con `admin`/`ed500` -> `/webfig/#Quick_Set` con la interfaz
  completa (menu Advanced, Interfaces, IP, System, Terminal...).
- Token de sesion (objeto `session` de la pagina): `id=2`, `txseq=1164`,
  `rxseq=4032`, `privKey` de 32 bytes (clave efimera curve25519). WebFig no usa
  cookie HTTP: cada operacion va por `POST /jsproxy` (200 en el log de red del
  navegador). Detalle en `session.txt`.
- Prueba REST en el mismo puerto (`rest-auth.txt`):
  - sin credenciales -> `401 Unauthorized`;
  - `admin:ed500` (Basic) -> `200 OK` con JSON real de
    `/rest/system/resource` (`version: 7.17 (stable)`, `board-name: CHR ...`).

## 3. Volcados HTML de los cuatro menus

Capturados desde la sesion autenticada del navegador tras navegar cada ruta
real de WebFig (`document.documentElement.outerHTML`). WebFig 7 sirve una sola
pagina y pinta los menus en cliente; no hay HTML por menu en el servidor, asi
que el volcado es el DOM autenticado de cada vista:

| Menu | Ruta | Fichero | Titulo / dato real |
|---|---|---|---|
| Interfaces | `#Interfaces` | `interfaces.html` (58.095 B) | `Interface List`; `ether1`, `lo` |
| IP | `#IP:Addresses` | `ip.html` (48.504 B) | `Address List`; `10.0.2.15/24` en `ether1` |
| Firewall | `#IP:Firewall` | `firewall.html` (54.245 B) | `Firewall`; Filter/NAT/Mangle/Raw |
| System | `#System:Resources` | `system.html` (49.000 B) | `Resources`; uptime, memoria, CPU |

`quick-set.html` (62.401 B) es la pantalla autenticada inicial (`Quick Set`).

## Malta (via descartada para WebFig)

Con `tools/ros_shim/` (simbolos `rb400_*`, `is_music_lite`, `mips_machgroup`,
`lzorle1x_1_compress`) y `mtdram` recompilado como MTD `RouterBoot`, la
licencia demo de 7.10/7.17 ya pasa, pero `loader` lee `/dev/flash` con los
ioctls `0x20004601`/`0x50004602` y `flash.ko` usa la base fisica
`0x1fc00000`, inexistente en Malta: `Fatal error 0x853` u OOM del kernel. Sin
una identidad RouterBoot real no hay `www` por esa via; la CHR si la sirve.
