from http.server import BaseHTTPRequestHandler
import datetime
import json
from api._store import load_schedule, save_schedule


class handler(BaseHTTPRequestHandler):
    def _send(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        try:
            req = json.loads(raw.decode("utf-8"))
            sheet_idx = int(req["sheetIndex"])
            row_idx = int(req["row"])
            col_idx = int(req["col"])
            value = str(req["value"])
            editor = str(req.get("editor", "")).strip() or "匿名成員"
        except Exception as e:
            self._send({"ok": False, "error": str(e)}, status=400)
            return

        data = load_schedule()
        sh = data["sheets"][sheet_idx]
        cell = sh["rows"][row_idx][col_idx]
        old_style = cell["s"]
        cell["v"] = value

        if old_style == 5 and "喜訊分享" not in value and value.strip() != "":
            cell["s"] = 4
        elif old_style == 4 and value.strip() == "":
            if col_idx > 0 and sh["rows"][row_idx][col_idx - 1]["v"].strip() in (
                "0920-1020", "0950-1020", "0925-1020"
            ):
                cell["s"] = 5
        elif "喜訊分享" in value:
            cell["s"] = 5

        data["version"] = int(data.get("version", 1)) + 1
        data["lastEditedBy"] = editor
        tw_time = datetime.datetime.utcnow() + datetime.timedelta(hours=8)
        data["lastEditedAt"] = tw_time.strftime("%Y/%m/%d %H:%M:%S")
        storage_mode = save_schedule(data)

        self._send({
            "ok": True,
            "version": data["version"],
            "lastEditedBy": data["lastEditedBy"],
            "lastEditedAt": data["lastEditedAt"],
            "style": cell["s"],
            "storage": storage_mode,
        })
