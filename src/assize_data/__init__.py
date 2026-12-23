"""Python client for Assize Data's open UK public datasets.

>>> import assize_data as ad
>>> ad.projects()                                                  # what there is
>>> ad.describe("uk-earthquakes")                                  # its tables, licence and credit line
>>> ad.query("uk-earthquakes", "events", min={"mag": 5}, limit=10)  # some rows
>>> ad.table("uk-earthquakes", "events").to_pandas()               # a whole table
>>> ad.search("dorset")                                            # every project at once

No key or sign-up. The data belongs to its publishers: give the ``credit`` line wherever you show it.
"""

from __future__ import annotations

import csv
import io
import json
import re
import time
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

__version__ = "0.1.0"
__all__ = ["AssizeError", "Client", "Rows", "describe", "iter_rows", "projects", "query", "search", "table"]

BASE_URL = "https://assizedata.co.uk/projects"
PAGE = 100
Scalar = str | int | float

_SLUG = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*\Z")
_TABLE = re.compile(r"[a-z0-9_]+\Z")
# The API's own parameters, which a column filter must not overwrite.
_RESERVED = {"limit", "offset", "q", "order"}


class AssizeError(Exception):
    """The API refused a request, or could not be reached. ``status`` is the HTTP status, if there was one."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


@dataclass
class Rows(Sequence[dict[str, Any]]):
    """Rows of a table, as dictionaries, with where they came from and the credit to give."""

    rows: list[dict[str, Any]]
    total: int
    project: str
    table: str
    page: str
    credit: str
    licence: dict[str, str] = field(default_factory=dict)

    def __getitem__(self, i):  # type: ignore[no-untyped-def]
        return self.rows[i]

    def __len__(self) -> int:
        return len(self.rows)

    def __repr__(self) -> str:
        return f"<Rows {self.project}/{self.table}: {len(self.rows):,} of {self.total:,}>"

    def to_pandas(self):  # type: ignore[no-untyped-def]
        """A pandas DataFrame; the credit and page are in ``df.attrs``."""
        try:
            import pandas as pd
        except ImportError as err:
            raise ImportError("to_pandas needs pandas: pip install 'assize-data[pandas]'") from err
        df = pd.DataFrame(self.rows)
        df.attrs.update(credit=self.credit, page=self.page, licence=self.licence)
        return df


class Client:
    """Talks to the API. The module's functions use a shared one; make your own to change the timeout or retries."""

    def __init__(self, base_url: str = BASE_URL, *, timeout: float = 60, retries: int = 2, user_agent: str | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self.user_agent = user_agent or f"assize-data-python/{__version__} (+https://assizedata.co.uk/projects/api/)"

    # -- requests

    def _open(self, path: str, params: Sequence[tuple[str, str]] = ()) -> bytes:
        url = f"{self.base_url}{path}" + (f"?{urlencode(params)}" if params else "")
        for attempt in range(self.retries + 1):
            try:
                with urlopen(Request(url, headers={"User-Agent": self.user_agent}), timeout=self.timeout) as res:
                    return res.read()
            except HTTPError as err:
                body = err.read()
                if (err.code == 429 or err.code >= 500) and attempt < self.retries:
                    time.sleep(_retry_after(err.headers.get("Retry-After"), attempt))
                    continue
                raise AssizeError(_message(body, err.code), err.code) from None
            except (URLError, TimeoutError) as err:
                if attempt < self.retries:
                    time.sleep(2**attempt)
                    continue
                raise AssizeError(f"could not reach {self.base_url}: {getattr(err, 'reason', err)}") from err
        raise AssertionError("unreachable")

    def _json(self, path: str, params: Sequence[tuple[str, str]] = ()) -> dict[str, Any]:
        return json.loads(self._open(path, params))

    # -- what there is

    def projects(self) -> list[dict[str, Any]]:
        """Every project: its slug (``project``), what it holds, who publishes it, and whether it offers ``data``."""
        return self._json("/api/v1/projects")["projects"]

    def describe(self, project: str) -> dict[str, Any]:
        """A project's source, licence, credit line, and its tables with their columns and row counts."""
        return self._json(f"/{_slug(project)}/data/index.json")

    def search(self, q: str, *, project: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
        """Places, organisations, things and years across every project, each with the ``url`` of its page."""
        params = [("q", q), ("limit", str(limit))]
        if project:
            params.append(("project", _slug(project)))
        return self._json("/api/v1/search", params)["results"]

    # -- rows

    def query(
        self,
        project: str,
        table: str,
        where: Mapping[str, Scalar | Sequence[Scalar]] | None = None,
        *,
        min: Mapping[str, Scalar] | None = None,
        max: Mapping[str, Scalar] | None = None,
        text: str | None = None,
        order: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> Rows:
        """Up to ``limit`` matching rows (more than 100 takes several requests).

        ``where`` matches columns exactly (a list matches any of its values; text ignores case), ``min`` and ``max``
        are inclusive ranges (numbers, or dates as YYYY-MM-DD), ``text`` is found anywhere in a row, and ``order`` is
        a column, with a leading ``-`` for largest first.
        """
        if limit < 1 or offset < 0:
            raise ValueError("limit must be 1 or more, and offset 0 or more")
        path = f"/{_slug(project)}/data/{_table(table)}.json"
        params = _filters(where, min, max, text, order)
        rows: list[dict[str, Any]] = []
        while True:
            want = limit - len(rows)
            page = self._json(path, [*params, ("limit", str(PAGE if want > PAGE else want)), ("offset", str(offset + len(rows)))])
            rows += page["rows"]
            if not page["rows"] or len(rows) >= limit or not page["next"]:
                return Rows(rows, page["total"], page["project"], page["table"], page["page"], page["credit"], page["licence"])

    def iter_rows(self, project: str, table: str, where: Mapping[str, Scalar | Sequence[Scalar]] | None = None, **filters: Any) -> Iterator[dict[str, Any]]:
        """Every matching row, fetched a page at a time. For a whole table, :meth:`table` takes one request."""
        offset = filters.pop("offset", 0)
        while True:
            page = self.query(project, table, where, limit=PAGE, offset=offset, **filters)
            yield from page
            offset += len(page)
            if not len(page) or offset >= page.total:
                return

    def table(self, project: str, table: str) -> Rows:
        """A whole table in one download, with numbers as numbers and blanks as ``None``."""
        about = self.describe(project)
        found = next((t for t in about["tables"] if t["name"] == table), None)
        if found is None:
            names = ", ".join(t["name"] for t in about["tables"]) or "none"
            raise AssizeError(f'{project} has no table "{table}" to download (it has: {names})', 404)
        types = {c["name"]: c["type"] for c in found["columns"]}
        text = self._open(f"/{_slug(project)}/data/{_table(table)}.csv").decode("utf-8")
        rows = [{k: _cell(v, types[k]) for k, v in row.items()} for row in csv.DictReader(io.StringIO(text, newline=""))]
        return Rows(rows, len(rows), about["project"], table, about["page"], about["credit"], about["licence"])


def _slug(s: str) -> str:
    if not _SLUG.match(s):
        raise ValueError(f"{s!r} is not a project: use the 'project' value from projects()")
    return s


def _table(s: str) -> str:
    if not _TABLE.match(s):
        raise ValueError(f"{s!r} is not a table name: see describe()")
    return s


def _column(s: str) -> str:
    if not _TABLE.match(s) or s in _RESERVED:
        raise ValueError(f"{s!r} is not a column that can be filtered on: see describe()")
    return s


def _filters(where, min, max, text, order) -> list[tuple[str, str]]:  # type: ignore[no-untyped-def]
    params: list[tuple[str, str]] = []
    for col, v in (where or {}).items():
        values = [v] if isinstance(v, (str, int, float)) else list(v)
        if not values:
            raise ValueError(f"no values given for {col!r}")
        params += [(_column(col), str(x)) for x in values]
    params += [(f"{_column(c)}.min", str(v)) for c, v in (min or {}).items()]
    params += [(f"{_column(c)}.max", str(v)) for c, v in (max or {}).items()]
    if text:
        params.append(("q", text))
    if order:
        params.append(("order", order))
    return params


def _cell(v: str, type_: str) -> Any:
    if v == "":
        return None
    # The CSV puts ' before a value a spreadsheet would run as a formula (=, +, -, @).
    if len(v) > 1 and v[0] == "'" and v[1] in "=+-@":
        v = v[1:]
    if type_ == "TEXT":
        return v
    n = float(v)
    return int(n) if type_ == "INTEGER" and n.is_integer() else n


def _retry_after(header: str | None, attempt: int) -> float:
    return float(header) if header and header.isdigit() and int(header) <= 120 else float(2**attempt)


def _message(body: bytes, status: int) -> str:
    try:
        return str(json.loads(body)["error"])
    except (ValueError, KeyError, TypeError):
        return f"the API answered {status}"


_client = Client()
projects = _client.projects
describe = _client.describe
search = _client.search
query = _client.query
iter_rows = _client.iter_rows
table = _client.table
