"""Classify every read and print the table in the write-up. Usage: python3 analyze.py"""

import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
FULL = 0.9
UNIX = "unix-domain (control)"


def wilson(k, n, z=1.959964):
    p, d = k / n, 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / d
    return max(0.0, c - h), min(1.0, c + h)


def classify(r):
    if r["rc"]:
        return "error"
    if r["delivered"] >= FULL * r["announced"]:
        return "full"
    if r["delivered"] == 0:
        return "empty"
    opened = 2 if ".tcp." in r["table"] else 1
    if r["delivered"] == opened and r["own"] in (opened, -1):
        return "own-only"
    return "partial"


def merge_unix(rows):
    """The Unix-domain header counts stream and datagram sockets together, so add the two reads."""
    dgram = {
        (r["round"], r["caller"], r["launcher"]): r["delivered"]
        for r in rows
        if r["table"] == "net.local.dgram.pcblist_n"
    }
    for r in rows:
        if r["table"] == "net.local.stream.pcblist_n":
            yield r | {
                "table": UNIX,
                "delivered": r["delivered"] + dgram[r["round"], r["caller"], r["launcher"]],
            }
        elif r["table"] != "net.local.dgram.pcblist_n":
            yield r


def summarise(rows):
    rows = list(merge_unix(rows))
    cells = defaultdict(list)
    for r in rows:
        if r["table"] != "scope":
            cells[r["caller"], r["launcher"], r["table"]].append(r)
    table = []
    for (caller, launcher, name), rs in sorted(cells.items()):
        kinds = defaultdict(int)
        for r in rs:
            kinds[classify(r)] += 1
        top, k = max(kinds.items(), key=lambda kv: kv[1])
        lo, hi = wilson(k, len(rs))
        table.append(
            {
                "caller": caller,
                "launcher": launcher,
                "table": name,
                "outcome": top,
                "k": k,
                "n": len(rs),
                "ci": [round(lo, 3), round(hi, 3)],
                "stable": len(kinds) == 1,
                "announced": [min(r["announced"] for r in rs), max(r["announced"] for r in rs)],
                "delivered": [min(r["delivered"] for r in rs), max(r["delivered"] for r in rs)],
            }
        )
    inet = [r for r in rows if r["table"] not in ("scope", UNIX)]
    cut = [r for r in inet if classify(r) in ("empty", "own-only")]
    kept = [r for r in inet if classify(r) in ("full", "partial")]
    scope = [r for r in rows if r["table"] == "scope"]
    return {
        "cells": table,
        "reads": len(inet),
        "withheld_reads": len(cut),
        "withheld_reads_reporting_an_error": sum(r["rc"] != 0 for r in cut),
        "highest_delivered_share_when_withheld": round(
            max(r["delivered"] / r["announced"] for r in cut), 4
        ),
        "lowest_delivered_share_when_granted": round(
            min(r["delivered"] / r["announced"] for r in kept), 4
        ),
        "granted_reads_below_90_percent": sum(classify(r) == "partial" for r in kept),
        "scope": {
            "rounds": len(scope),
            "own_listeners_seen": sorted({r["own_seen"] for r in scope}),
            "child_listeners_seen": sorted({r["child_seen"] for r in scope}),
        },
    }


def main():
    rows = [json.loads(line) for line in open(HERE / "results" / "runs.jsonl")]
    s = summarise(rows)
    (HERE / "results" / "summary.json").write_text(json.dumps(s, indent=1) + "\n")
    for c in s["cells"]:
        print(
            f"{c['caller']:13}{c['launcher']:16}{c['table']:38}{c['outcome']:9}{c['k']}/{c['n']}  "
            f"announced {c['announced']} delivered {c['delivered']}"
        )
    print({k: v for k, v in s.items() if k != "cells"})


if __name__ == "__main__":
    main()
