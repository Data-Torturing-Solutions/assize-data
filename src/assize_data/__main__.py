"""assize-data on the command line: list the projects, describe one, download a table, or search."""

from __future__ import annotations

import argparse
import csv
import json
import sys

from . import AssizeError, __version__, describe, projects, search, table


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="assize-data", description="Assize Data's open UK public datasets.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("projects", help="list every project")
    d = sub.add_parser("describe", help="a project's tables, licence and credit line")
    d.add_argument("project")
    g = sub.add_parser("get", help="a whole table, as CSV or JSON")
    g.add_argument("project")
    g.add_argument("table")
    g.add_argument("--json", action="store_true", help="JSON instead of CSV")
    s = sub.add_parser("search", help="search every project")
    s.add_argument("query")
    a = p.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", newline="")
    try:
        if a.cmd == "projects":
            for x in projects():
                print(f"{x['project']:32} {x['short']}{'' if x['data'] else ' (pages only)'}")
        elif a.cmd == "describe":
            print(json.dumps(describe(a.project), indent=2, ensure_ascii=False))
        elif a.cmd == "search":
            for x in search(a.query):
                print(f"{x['title']}\n  {x['url']}")
        else:
            rows = table(a.project, a.table)
            if a.json:
                print(json.dumps(list(rows), indent=1, ensure_ascii=False))
            elif len(rows):
                w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
                w.writeheader()
                w.writerows(rows)
            print(rows.credit, file=sys.stderr)
    except (AssizeError, ValueError) as err:
        print(f"assize-data: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
