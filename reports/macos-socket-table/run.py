"""Run every caller x launcher cell for N rounds and write counts to results/runs.jsonl.

macOS only, no root, no network traffic. Records counts, never addresses or process names.
Usage: /usr/bin/python3 run.py [rounds], from a shell with no ad-hoc signed ancestor. A Homebrew,
uv or pyenv Python is ad-hoc signed and would itself blind the Apple tools it starts.
"""

import base64
import json
import os
import platform
import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
BLENDER = Path(
    os.environ.get("DEVID_PYTHON_HOST", "/Applications/Blender.app/Contents/MacOS/Blender")
)
SYSCTL_TABLES = [
    f"net.inet.{p}.{t}" for p in ("tcp", "udp") for t in ("pcblist", "pcblist64", "pcblist_n")
]
UNIX = ["net.local.stream.pcblist_n", "net.local.dgram.pcblist_n"]


def out(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, check=True, **kw).stdout


def adhoc(prefix):
    return json.loads(out([*prefix, BUILD / "probe"]))


def devid(prefix):
    text = out(
        [*prefix, BLENDER, "--background", "--factory-startup", "--python", HERE / "devid_probe.py"]
    ).decode()
    got = json.loads(re.search(r"^PROBE(.*)$", text, re.M).group(1))
    for table, raw in re.findall(r"^CHILD(\S+) (\S*)$", text, re.M):
        child = json.loads(out([BUILD / "probe", "parse", table], input=base64.b64decode(raw)))
        got[f"sysctl child: {table}"] = child[table]
    return got


def sysctl(prefix):
    got = {}
    for t in [*SYSCTL_TABLES, *UNIX]:
        raw = out([*prefix, "/usr/sbin/sysctl", "-b", t])
        got |= json.loads(out([BUILD / "probe", "parse", t], input=raw))
    return got


def netstat(prefix):
    got = {}
    for proto in ("tcp", "udp"):
        rows = len(
            re.findall(
                rf"^{proto}\d",
                out([*prefix, "/usr/sbin/netstat", "-an", "-p", proto]).decode(),
                re.M,
            )
        )
        announced = json.loads(out([BUILD / "probe"]))[f"net.inet.{proto}.pcblist_n"]["announced"]
        got[f"netstat -p {proto}"] = {
            "rc": 0,
            "errno": 0,
            "announced": announced,
            "delivered": rows,
            "own": -1,
        }
    return got


def check_ancestors():
    """Stop unless this process and all its ancestors are Apple or Developer ID signed."""
    pid = os.getpid()
    while pid > 1:
        ppid, path = (
            out(["/bin/ps", "-o", "ppid=,comm=", "-p", str(pid)]).decode().strip().split(None, 1)
        )
        info = subprocess.run(
            ["/usr/bin/codesign", "-dv", "--verbose=2", path.lstrip("-")],
            capture_output=True,
            text=True,
        ).stderr
        if "Authority=Apple Root CA" not in info:
            sys.exit(
                f"ancestor {Path(path).name} is not Apple or Developer ID signed; run with /usr/bin/python3"
            )
        pid = int(ppid)


def build():
    BUILD.mkdir(exist_ok=True)
    for name in ("probe", "launcher"):
        subprocess.run(
            ["/usr/bin/clang", "-Wall", "-O1", "-o", BUILD / name, HERE / f"{name}.c"], check=True
        )


def main():
    check_ancestors()
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    build()
    callers = {"adhoc": adhoc, "sysctl": sysctl, "netstat": netstat}
    if BLENDER.exists():
        callers["developer-id"] = devid
    cells = [(c, l) for c in callers for l in ("shell", "adhoc-launcher")]
    rng = random.Random(20261223)
    results = HERE / "results"
    results.mkdir(exist_ok=True)
    meta = {
        "os": platform.mac_ver()[0],
        "build": out(["sw_vers", "-buildVersion"]).decode().strip(),
        "kernel": platform.release(),
        "arch": platform.machine(),
        "rounds": rounds,
    }
    (results / "environment.json").write_text(json.dumps(meta, indent=1) + "\n")
    with open(results / "runs.jsonl", "w") as f:
        for r in range(rounds):
            rng.shuffle(cells)
            for caller, launcher in cells:
                prefix = [] if launcher == "shell" else [str(BUILD / "launcher")]
                for table, v in callers[caller](prefix).items():
                    f.write(
                        json.dumps(
                            {
                                "round": r,
                                "caller": caller,
                                "launcher": launcher,
                                "table": table,
                                **v,
                            }
                        )
                        + "\n"
                    )
            scope = json.loads(out([BUILD / "probe", "scope"]))["scope"]
            f.write(
                json.dumps(
                    {"round": r, "caller": "adhoc", "launcher": "shell", "table": "scope", **scope}
                )
                + "\n"
            )
            print(f"round {r + 1}/{rounds}", flush=True)


if __name__ == "__main__":
    main()
