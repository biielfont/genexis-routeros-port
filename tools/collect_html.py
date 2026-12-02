#!/usr/bin/env python3
"""Recibe HTML por POST desde el navegador autenticado y lo guarda en disco.

Uso: collect_html.py <directorio_salida> [puerto]
El navegador hace fetch(..., {method:"POST", mode:"no-cors", body:html}).
"""
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    outdir = "."
    names = {"root": "root-session.html", "quick": "quick-set.html",
             "interfaces": "interfaces.html", "ip": "ip.html",
             "firewall": "firewall.html", "system": "system.html"}

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(n)
        key = self.path.strip("/").split("?")[0] or "root"
        name = self.names.get(key, key.replace("/", "_") + ".html")
        path = os.path.join(self.outdir, name)
        with open(path, "wb") as f:
            f.write(body)
        print(f"{name}: {len(body)} bytes", flush=True)
        self.send_response(204)
        self._cors()
        self.end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    Handler.outdir = sys.argv[1]
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 18081
    os.makedirs(Handler.outdir, exist_ok=True)
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
