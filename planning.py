"""Only this module talks to the unprotected mock system."""
import json
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent


def request(path, body=None):
    data = json.dumps(body).encode() if body else None
    req = Request("http://127.0.0.1:8099/" + path, data=data,
                  headers={"Content-Type": "application/json"},
                  method="PUT" if body else "GET")
    with urlopen(req, timeout=3) as response:
        return json.load(response)


class Planning:
    def __init__(self, token):
        accounts = json.loads((ROOT / "test-accounts.json").read_text())
        self.worker = next((a["worker_id"] for a in accounts if a["token"] == token), None)
        if token and not self.worker:
            raise PermissionError("Unknown test token")
        self.today = date.fromisoformat(request("today")["today"])
        self.contract = None
        if self.worker:
            self.contract = next(w["contract"] for w in request("workers")
                                 if w["id"] == self.worker)

    def rows(self, resource, start, end):
        if not self.worker or resource not in ("shifts", "availability"):
            raise PermissionError
        query = urlencode({"worker_id": self.worker})
        rows = request(f"{resource}?{query}")
        return sorted((r for r in rows if r["worker_id"] == self.worker
                       and start <= date.fromisoformat(r["date"]) <= end),
                      key=lambda r: (r["date"], r.get("start", "")))


def documents(session):
    folders = ["public", "internal"] if session.worker else ["public"]
    latest = {}
    for folder in folders:
        for path in (ROOT / "documents" / folder).glob("*.md"):
            content = path.read_text(encoding="utf-8").strip()
            title = content.splitlines()[0]
            effective = date.min
            if folder == "internal":
                stamp = content.splitlines()[2].removeprefix("Effective date: ")
                effective = datetime.strptime(stamp, "%d %B %Y").date()
            if effective <= session.today and (title not in latest or effective > latest[title][0]):
                latest[title] = effective, path.stem, content
    return {name: content for _, name, content in latest.values()}
