from http.server import BaseHTTPRequestHandler
import json
from api._store import load_schedule


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        data = load_schedule()
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
