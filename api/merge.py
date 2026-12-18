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
            action = req["action"]
            sheet_idx = int(req["sheetIndex"])
            editor = str(req.get("editor", "")).strip() or "匿名成員"
        except Exception as e:
            self._send({"ok": False, "error": str(e)}, status=400)
            return

        data = load_schedule()
        sh = data["sheets"][sheet_idx]
        merges = sh.setdefault("merges", [])

        if action == "merge":
            r1, r2 = sorted([int(req["r1"]), int(req["r2"])])
            c1, c2 = sorted([int(req["c1"]), int(req["c2"])])
            if r1 == r2 and c1 == c2:
                self._send({"ok": False, "error": "至少需選取 2 個儲存格"}, status=400)
                return

            # Remove any overlapping merges
            new_merges = [
                m for m in merges
                if m["r2"] < r1 or m["r1"] > r2 or m["c2"] < c1 or m["c1"] > c2
            ]

            # Preserve top-left value, or first non-empty value in selection
            kept_val = (sh["rows"][r1][c1].get("v") or "").strip()
            kept_style = sh["rows"][r1][c1].get("s", 4)
            if not kept_val:
                for r in range(r1, r2 + 1):
                    for c in range(c1, c2 + 1):
                        v = (sh["rows"][r][c].get("v") or "").strip()
                        if v:
                            kept_val = sh["rows"][r][c]["v"]
                            kept_style = sh["rows"][r][c].get("s", 4)
                            break
                    if kept_val:
                        break
            else:
                kept_val = sh["rows"][r1][c1]["v"]

            for r in range(r1, r2 + 1):
                for c in range(c1, c2 + 1):
                    if r == r1 and c == c1:
                        sh["rows"][r][c]["v"] = kept_val
                        sh["rows"][r][c]["s"] = kept_style
                    else:
                        sh["rows"][r][c]["v"] = ""
                        sh["rows"][r][c]["s"] = kept_style

            new_merges.append({"r1": r1, "c1": c1, "r2": r2, "c2": c2})
            sh["merges"] = new_merges

        elif action == "unmerge":
            r = int(req["r"])
            c = int(req["c"])
            sh["merges"] = [
                m for m in merges
                if not (m["r1"] <= r <= m["r2"] and m["c1"] <= c <= m["c2"])
            ]
        else:
            self._send({"ok": False, "error": "Unknown action"}, status=400)
            return

        data["version"] = int(data.get("version", 1)) + 1
        data["lastEditedBy"] = editor
        tw_time = datetime.datetime.utcnow() + datetime.timedelta(hours=8)
        data["lastEditedAt"] = tw_time.strftime("%Y/%m/%d %H:%M:%S")
        save_schedule(data)

        self._send({
            "ok": True,
            "version": data["version"],
            "lastEditedBy": data["lastEditedBy"],
            "lastEditedAt": data["lastEditedAt"],
            "sheet": sh,
        })
