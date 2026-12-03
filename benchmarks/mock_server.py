from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import sleep
from urllib.parse import parse_qs, urlsplit


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        address = urlsplit(self.path)
        code = {"/ok": 200, "/missing": 404, "/error": 500, "/slow": 200}.get(address.path, 404)
        if address.path == "/slow":
            delay = float(parse_qs(address.query).get("delay", ["0.25"])[0])
            sleep(min(10, max(0, delay)))
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
