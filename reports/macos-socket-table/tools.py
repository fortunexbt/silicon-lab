"""Row counts of netstat and lsof when a common developer tool is their parent. Exploratory.

Usage: /usr/bin/python3 tools.py [rounds]. Skips tools that aren't installed.
"""

import json
import random
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from run import HERE, check_ancestors, out

ASK = (
    "/usr/sbin/netstat -an -p tcp | /usr/bin/grep -c '^tcp'; "
    "/usr/sbin/lsof -nP -iTCP 2>/dev/null | /usr/bin/grep -c TCP"
)
NODE = "console.log(require('child_process').spawnSync('/bin/sh',['-c',process.argv.at(-1)]).stdout.toString())"
PY = "import subprocess,sys;print(subprocess.run(['/bin/sh','-c',sys.argv[1]],stdout=subprocess.PIPE,text=True).stdout)"
BREW = Path("/opt/homebrew/bin")
TOOLS = {
    "Apple /bin/zsh": ("/bin/zsh", ["-c", ASK]),
    "Homebrew tmux": (BREW / "tmux", None),
    "Homebrew bash": (BREW / "bash", ["-c", ASK + "; true"]),
    "Homebrew node": (BREW / "node", ["-e", NODE, "--", ASK]),
    "Homebrew python3": (BREW / "python3", ["-c", PY, ASK]),
    "nodejs.org node": (Path.home() / ".local/bin/node", ["-e", NODE, "--", ASK]),
    "Bun": (BREW / "bun", ["-e", NODE, "--", ASK]),
}


def signature(path):
    text = subprocess.run(
        ["/usr/bin/codesign", "-dv", "--verbose=2", str(Path(path).resolve())],
        capture_output=True,
        text=True,
    ).stderr
    if "Authority=Developer ID" in text:
        return "Developer ID"
    return (
        "Apple"
        if "Authority=Apple Root CA" in text
        else "ad-hoc"
        if "adhoc" in text
        else "unsigned"
    )


def in_tmux(path):
    with tempfile.TemporaryDirectory() as d:
        done, script = Path(d) / "done", Path(d) / "ask.sh"
        script.write_text(f"({ASK}) > {d}/out; mv {d}/out {done}\n")
        subprocess.run(
            [path, "-L", "sockettable", "new-session", "-d", f"/bin/sh {script}"], check=True
        )
        for _ in range(600):
            if done.exists():
                return done.read_text()
            time.sleep(0.1)
    raise TimeoutError("tmux")


def main():
    check_ancestors()
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    have = {n: t for n, t in TOOLS.items() if Path(t[0]).exists()}
    rows = {
        n: {"tool": n, "signature": signature(t[0]), "netstat_rows": [], "lsof_rows": []}
        for n, t in have.items()
    }
    order = list(have)
    rng = random.Random(20261223)
    for _ in range(rounds):
        rng.shuffle(order)
        for n in order:
            path, args = have[n]
            text = in_tmux(str(path)) if args is None else out([str(path), *args]).decode()
            netstat, lsof = map(int, re.findall(r"^\d+$", text, re.M))
            rows[n]["netstat_rows"].append(netstat)
            rows[n]["lsof_rows"].append(lsof)
    (HERE / "results/tools.json").write_text(json.dumps(list(rows.values()), indent=1) + "\n")
    for r in rows.values():
        print(
            f"{r['tool']:18}{r['signature']:14}netstat {min(r['netstat_rows'])}-{max(r['netstat_rows'])}  "
            f"lsof {min(r['lsof_rows'])}-{max(r['lsof_rows'])}  n={rounds}"
        )


if __name__ == "__main__":
    main()
