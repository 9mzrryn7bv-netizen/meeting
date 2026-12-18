from http.server import BaseHTTPRequestHandler
from api._store import load_schedule, build_xlsx_bytes


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        data = load_schedule()
        xlsx_bytes = build_xlsx_bytes(data)
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        self.send_header(
            "Content-Disposition",
            "attachment; filename=\"2027_morning_meeting_schedule.xlsx\"; filename*=UTF-8''116%E5%B9%B4(2027)%E6%97%A9%E6%9C%83%E8%A1%8C%E4%BA%8B%E6%9B%86_1-12%E6%9C%88.xlsx",
        )
        self.send_header("Content-Length", str(len(xlsx_bytes)))
        self.end_headers()
        self.wfile.write(xlsx_bytes)
