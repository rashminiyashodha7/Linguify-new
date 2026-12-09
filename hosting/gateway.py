"""Linguify gateway: the single public address of the hosted system.

Serves the built web client (linguify-frontend-web-main/dist) and forwards /api/... calls to the five
services, which listen on 127.0.0.1 only. /internal/... endpoints are never forwarded, so service-to-
service calls cannot be reached from outside. A leading /gw is removed first (see make_env.py).

usage: python gateway.py [--host 0.0.0.0] [--port 8080]
"""
import argparse
import os

import requests
from flask import Flask, Response, request, send_from_directory
from waitress import serve

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(os.path.dirname(HERE), "linguify-frontend-web-main", "dist")

ROUTES = [  # path prefix -> service
    ("/api/auth", "http://127.0.0.1:5001"),
    ("/api/session", "http://127.0.0.1:5002"),
    ("/api/assessment", "http://127.0.0.1:5003"),
    ("/api/learning", "http://127.0.0.1:5004"),
    ("/api/portal", "http://127.0.0.1:5005"),
    ("/api/billing", "http://127.0.0.1:5005"),
]
PORTAL = "http://127.0.0.1:5005"
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers",
       "transfer-encoding", "upgrade", "content-encoding", "content-length", "host"}

app = Flask(__name__, static_folder=None)
session = requests.Session()


def target(path):
    gw = path.startswith("/gw/")
    if gw:
        path = path[3:]
    for prefix, base in ROUTES:
        if path == prefix or path.startswith(prefix + "/"):
            return base + path
    return PORTAL + path if gw and not path.startswith("/internal") else None


@app.route("/health")
def health():
    status = {}
    for name, port in (("identity", 5001), ("orchestrator", 5002), ("assessment", 5003),
                       ("learning", 5004), ("portal", 5005)):
        try:
            session.get(f"http://127.0.0.1:{port}/", timeout=3)
            status[name] = "up"
        except requests.RequestException:
            status[name] = "down"
    code = 200 if all(v == "up" for v in status.values()) else 503
    return status, code


@app.route("/", defaults={"path": ""}, methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
@app.route("/<path:path>", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def entry(path):
    if "/internal/" in "/" + path + "/":  # service-to-service endpoints (e.g. /api/auth/internal/...) stay private
        return {"error": "Not found"}, 404
    url = target("/" + path)
    if url:
        return forward(url)
    if path.startswith(("api/", "gw/", "internal/")):
        return {"error": "Not found"}, 404
    if path and os.path.isfile(os.path.join(DIST, path)):
        return send_from_directory(DIST, path)
    return send_from_directory(DIST, "index.html")  # client-side routes such as /dashboard


LOOPBACK = {"127.0.0.1", "::1"}


def client():
    """The visitor's address and scheme. Behind the Cloudflare Tunnel every request arrives from cloudflared on
    this PC, so the visitor's own address is taken from CF-Connecting-IP; that header is trusted only on
    loopback connections, so a device on the network cannot fake it. Per-address limits (contact form,
    password reset) then apply to each visitor, not to everyone at once."""
    remote = request.remote_addr or ""
    cf_ip = request.headers.get("CF-Connecting-IP", "").strip()
    if remote in LOOPBACK and cf_ip:
        return cf_ip, "https"
    return remote, request.scheme


def forward(url):
    headers = {k: v for k, v in request.headers if k.lower() not in HOP}
    ip, scheme = client()
    headers["X-Forwarded-For"] = ip
    headers["X-Forwarded-Proto"] = scheme
    try:
        r = session.request(request.method, url, params=request.args, data=request.get_data(),
                            headers=headers, allow_redirects=False, timeout=300, stream=True)
    except requests.RequestException:
        return {"error": "Service unavailable, please try again shortly."}, 503
    out = [(k, v) for k, v in r.raw.headers.items() if k.lower() not in HOP]
    return Response(r.iter_content(64 * 1024), status=r.status_code, headers=out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    a = ap.parse_args()
    print(f"Linguify gateway on http://{a.host}:{a.port}  (client: {DIST})", flush=True)
    serve(app, host=a.host, port=a.port, threads=16, max_request_body_size=50 * 1024 * 1024)
