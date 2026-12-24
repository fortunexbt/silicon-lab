"""Does wrapping the ad-hoc probe in an app bundle change what it may read?

Usage: /usr/bin/python3 bundle.py [rounds]
"""

import json
import plistlib
import random
import shutil
import subprocess
import sys

from analyze import classify
from run import BUILD, HERE, build, check_ancestors, out


def make(name, main, *flags):
    app = BUILD / f"{name}.app"
    shutil.rmtree(app, ignore_errors=True)
    (app / "Contents/MacOS").mkdir(parents=True)
    shutil.copy(BUILD / main, app / "Contents/MacOS" / main)
    with open(app / "Contents/Info.plist", "wb") as f:
        plistlib.dump(
            {
                "CFBundleIdentifier": f"local.socket-table.{name}",
                "CFBundleExecutable": main,
                "CFBundlePackageType": "APPL",
                "CFBundleName": name,
                "LSUIElement": True,
            },
            f,
        )
    subprocess.run(
        ["/usr/bin/codesign", "-f", "-s", "-", *flags, app], check=True, capture_output=True
    )
    return app / "Contents/MacOS" / main


def main():
    check_ancestors()
    build()
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    hard = ("-o", "runtime")
    forms = {
        "bare": (BUILD / "probe", BUILD / "launcher"),
        "bundle": (make("probe-plain", "probe"), make("parent-plain", "launcher")),
        "bundle, hardened": (
            make("probe-hard", "probe", *hard),
            make("parent-hard", "launcher", *hard),
        ),
    }
    table = "net.inet.tcp.pcblist_n"
    cells = [(f, how) for f in forms for how in ("shell", "adhoc-launcher", "parent of sysctl")]
    rng, rows = random.Random(20261223), []
    for r in range(rounds):
        rng.shuffle(cells)
        for form, how in cells:
            probe, parent = forms[form]
            if how == "parent of sysctl":
                raw = out([parent, "/usr/sbin/sysctl", "-b", table])
                got = json.loads(out([BUILD / "probe", "parse", table], input=raw))[table]
            else:
                got = json.loads(out(([BUILD / "launcher"] if how != "shell" else []) + [probe]))[
                    table
                ]
            rows.append({"round": r, "form": form, "how": how, "table": table, **got})
    (HERE / "results/bundle.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows))
    for form, how in sorted(cells):
        rs = [x for x in rows if (x["form"], x["how"]) == (form, how)]
        kinds = sorted({classify(x) for x in rs})
        print(
            f"{form:18}{how:18}{'/'.join(kinds):10} n={len(rs)} delivered {min(x['delivered'] for x in rs)}-{max(x['delivered'] for x in rs)}"
            f" of {min(x['announced'] for x in rs)}-{max(x['announced'] for x in rs)}"
        )


if __name__ == "__main__":
    main()
