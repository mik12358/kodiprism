#!/usr/bin/env python3
"""Self-signed HTTPS in front of a local HTTP server, logging "<path> <user agent> <status>" per request (test tool).
When the file /tmp/delay exists, big pictures (/fit_*) asked by Kodi arrive after that many seconds.

    python3 tools/tls_proxy.py <cert+key pem> <listen port> <upstream url> <log file>
"""
import http.server
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

pem, port, up, log = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
open(log, "a").close()


class H(http.server.BaseHTTPRequestHandler):
    def go(self):
        n = int(self.headers.get("Content-Length") or 0)
        h = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "connection", "accept-encoding")}
        req = urllib.request.Request(up + self.path, data=self.rfile.read(n) if n else None, headers=h, method=self.command)
        try:
            r = urllib.request.urlopen(req, timeout=60)
        except urllib.error.HTTPError as e:
            r = e
        body = r.read()
        if self.command == "GET" and "/fit_" in self.path and os.path.exists("/tmp/delay") and "KodiPrism" not in str(self.headers.get("User-Agent")):
            time.sleep(float(open("/tmp/delay").read()))
        with open(log, "a") as fh:
            fh.write("%s %s %s %d\n" % (self.command, self.path.split("/")[-1][:40], self.headers.get("User-Agent"), r.status))
        self.send_response(r.status)
        for k, v in r.headers.items():
            if k.lower() not in ("transfer-encoding", "connection", "content-length"):
                self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    do_GET = do_POST = do_HEAD = go

    def log_message(self, *a):
        pass


s = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
c.load_cert_chain(pem)
s.socket = c.wrap_socket(s.socket, server_side=True)
s.serve_forever()
