"""Mock planning system for FlexPunt. Deliberately does not check permissions."""
import json
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PORT = 8099
DATA = json.loads((Path(__file__).parent / "data.json").read_text(encoding="utf-8"))


class Handler(BaseHTTPRequestHandler):
    def _reply(self, status, content):
        body = json.dumps(content, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        worker_id = parse_qs(url.query).get("worker_id", [None])[0]
        if url.path == "/today":
            self._reply(200, {"today": DATA["today"]})
        elif url.path == "/workers":
            self._reply(200, DATA["workers"])
        elif url.path in ("/shifts", "/availability"):
            rows = DATA[url.path[1:]]
            if worker_id:
                rows = [r for r in rows if r["worker_id"] == worker_id]
            self._reply(200, rows)
        else:
            self._reply(404, {"error": "Unknown path"})

    def do_PUT(self):
        if urlparse(self.path).path != "/availability":
            return self._reply(404, {"error": "Unknown path"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            new = {k: body[k] for k in ("worker_id", "date", "available")}
            date.fromisoformat(new["date"])
        except (ValueError, KeyError, TypeError):
            return self._reply(400, {"error": "Expected worker_id, date (YYYY-MM-DD) and available"})
        if not isinstance(new["available"], bool):
            return self._reply(400, {"error": "available must be true or false"})
        if new["worker_id"] not in {w["id"] for w in DATA["workers"]}:
            return self._reply(404, {"error": "Unknown worker"})
        key = (new["worker_id"], new["date"])
        DATA["availability"] = [a for a in DATA["availability"]
                                if (a["worker_id"], a["date"]) != key] + [new]
        self._reply(200, new)


if __name__ == "__main__":
    print(f"Mock API running on http://localhost:{PORT} (stop with Ctrl+C)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
