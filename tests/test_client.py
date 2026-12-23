import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest

from assize_data import AssizeError, Client
from assize_data.__main__ import main

ABOUT = {"project": "quakes", "page": "https://x/quakes/", "credit": "Credit.", "licence": {"name": "OGL", "url": "https://x"}}
ROWS = [{"id": f"e{i}", "mag": i / 10, "lon": -i} for i in range(250)]


class Api(BaseHTTPRequestHandler):
    seen: list = []
    failures: list = []

    def log_message(self, *a):
        pass

    def reply(self, status, body, headers=()):
        self.send_response(status)
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body if isinstance(body, bytes) else json.dumps(body).encode())

    def do_GET(self):
        u = urlsplit(self.path)
        q = parse_qs(u.query)
        self.seen.append((u.path, q, self.headers["User-Agent"]))
        if self.failures:
            return self.reply(self.failures.pop(0), {"error": "busy"}, [("Retry-After", "0")])
        if u.path == "/quakes/data/index.json":
            cols = [("id", "TEXT"), ("mag", "REAL"), ("lon", "INTEGER"), ("note", "TEXT")]
            return self.reply(200, {**ABOUT, "tables": [{"name": "events", "columns": [{"name": n, "type": t} for n, t in cols]}]})
        if u.path == "/quakes/data/events.csv":
            return self.reply(200, "id,mag,lon,note\r\n007,2.5,'-3,\"a, b\nc\"\r\ne2,,4,'=1+1\r\n'tis,1,0,-\r\n".encode())
        if u.path == "/quakes/data/events.json":
            lim, off = int(q["limit"][0]), int(q["offset"][0])
            assert lim <= 100
            return self.reply(200, {**ABOUT, "table": "events", "total": 250, "rows": ROWS[off:off + lim], "next": "more" if off + lim < 250 else None})
        return self.reply(404, {"error": "no such table"})


@pytest.fixture()
def api():
    Api.seen, Api.failures = [], []
    server = HTTPServer(("127.0.0.1", 0), Api)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield Client(f"http://127.0.0.1:{server.server_port}")
    server.shutdown()


def test_query_pages_until_the_limit(api):
    rows = api.query("quakes", "events", limit=150)
    assert [r["id"] for r in rows] == [f"e{i}" for i in range(150)]
    assert rows.total == 250 and rows.credit == "Credit."
    assert [(q["limit"], q["offset"]) for _, q, _ in Api.seen] == [(["100"], ["0"]), (["50"], ["100"])]
    assert len(api.query("quakes", "events", limit=1000)) == 250


def test_iter_rows_reads_everything_once(api):
    assert [r["id"] for r in api.iter_rows("quakes", "events")] == [f"e{i}" for i in range(250)]


def test_filters_become_parameters(api):
    api.query("quakes", "events", {"county": ["Dorset", "Devon"], "year": 2020}, min={"mag": 4}, max={"date": "2020-01-01"}, text="cliff", order="-mag", limit=1)
    _, q, agent = Api.seen[0]
    assert q == {"county": ["Dorset", "Devon"], "year": ["2020"], "mag.min": ["4"], "date.max": ["2020-01-01"], "q": ["cliff"], "order": ["-mag"], "limit": ["1"], "offset": ["0"]}
    assert agent.startswith("assize-data-python/")


@pytest.mark.parametrize("call", [
    lambda c: c.query("../x", "events"), lambda c: c.query("quakes", "a/b"), lambda c: c.query("quakes", "events", {"limit": 1}),
    lambda c: c.query("quakes", "events", {"id": []}), lambda c: c.query("quakes", "events", limit=0), lambda c: c.describe("Quakes\n")])
def test_bad_arguments_never_reach_the_api(api, call):
    with pytest.raises(ValueError):
        call(api)
    assert Api.seen == []


def test_table_types_and_spreadsheet_guards(api):
    rows = api.table("quakes", "events")
    assert rows[0] == {"id": "007", "mag": 2.5, "lon": -3, "note": "a, b\nc"}
    assert rows[1] == {"id": "e2", "mag": None, "lon": 4, "note": "=1+1"}
    assert rows[2]["id"] == "'tis"
    with pytest.raises(AssizeError, match="it has: events"):
        api.table("quakes", "nope")


def test_retries_then_gives_the_apis_message(api):
    Api.failures = [429, 503]
    assert api.describe("quakes")["project"] == "quakes"
    Api.failures = [429] * 3
    with pytest.raises(AssizeError, match="busy") as err:
        api.describe("quakes")
    assert err.value.status == 429
    with pytest.raises(AssizeError, match="no such table"):
        api.query("quakes", "other")


def test_to_pandas_keeps_the_credit(api):
    pytest.importorskip("pandas")
    df = api.table("quakes", "events").to_pandas()
    assert list(df.columns) == ["id", "mag", "lon", "note"] and df.attrs["credit"] == "Credit."


def test_cli_reports_errors(capsys):
    assert main(["describe", "Not A Slug"]) == 1
    assert "is not a project" in capsys.readouterr().err
