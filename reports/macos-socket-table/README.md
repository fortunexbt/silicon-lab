# Who may read the macOS 27 socket table?

On macOS 27.3.1, `netstat` prints no TCP or UDP sockets when any program in its parent chain is ad-hoc signed. It exits normally and prints no error. Homebrew's tmux, bash, node and python3 are ad-hoc signed, and so is everything your compiler builds on the machine.

## Results

Rows printed when each tool is the parent, 10 shuffled rounds each ([results/tools.json](results/tools.json)):

| Parent | Signature | `netstat -an -p tcp` | `lsof -nP -iTCP` |
| --- | --- | --- | --- |
| Apple zsh | Apple | 356 to 434 | 335 to 421 |
| Homebrew tmux 3.8 | ad hoc | **0** | 334 to 428 |
| Homebrew bash | ad hoc | **0** | 333 to 433 |
| Homebrew node 26.13.1 | ad hoc | **0** | 334 to 420 |
| Homebrew python3 | ad hoc | **0** | 335 to 433 |
| nodejs.org node 24.18.0 | Developer ID | 366 to 425 | 334 to 413 |
| Bun 1.3.12 | Developer ID | 368 to 424 | 335 to 418 |

The kernel tables behind it, `net.inet.{tcp,udp}.pcblist`, `pcblist64` and `pcblist_n`, 20 shuffled rounds per cell ([results/summary.json](results/summary.json), [results/bundle.jsonl](results/bundle.jsonl)):

| Who reads the table | Clean parent chain | One ad-hoc signed parent |
| --- | --- | --- |
| `netstat`, which holds Apple's `com.apple.private.network.statistics` entitlement | everything | nothing, 40 of 40 |
| `sysctl` | everything | nothing, 120 of 120 |
| Developer ID signed program | everything | everything |
| Ad-hoc signed app bundle | everything | only its own sockets, 40 of 40 |
| Ad-hoc signed bare executable | only its own sockets, 120 of 120 | only its own sockets, 120 of 120 |

- **No error.** In all 440 withheld reads of the main run the call returned 0 and the header still announced the full number of sockets.
- **A wide margin.** Withheld reads delivered at most 1.5% of the announced count, granted reads at least 68%. Granted reads can fall short because sockets close between the count and the copy.
- **Own means own.** A program that opened 2 listeners while its child held 3 saw its 2 and none of the child's, 20 of 20.
- **Unix-domain sockets are not affected.** That control was complete for every caller.

## What to do

- Don't read an empty `netstat` as "no connections" or "port free" on macOS 27. Compare the announced count with the records you got, or check that you can see a socket you didn't open.
- For your own user's processes, use `lsof` or read descriptors through libproc (`PROC_PIDLISTFDS`, `PROC_PIDFDSOCKETINFO`). Neither depended on the parent here. Without root they don't show other users' sockets.
- Test the signed build. A port scanner can pass as a Developer ID release and find nothing under `swift run`, `cargo run` or CI on the same Mac.

## Pre-registered predictions

[PREREGISTRATION.md](PREREGISTRATION.md) was committed first, and each of its four amendments before the run it changed.

| | Prediction | Outcome |
| --- | --- | --- |
| H1 | A bare ad-hoc program gets only its own sockets, return code 0 | held, 240 of 240 |
| H2 | A Developer ID program is also cut off | **wrong**, it reads everything |
| H3 | `sysctl` and `netstat` are full from the shell and cut off under an ad-hoc parent | held |
| H4 | Unix-domain tables are full for everyone | held |
| H5 | A parent doesn't see its child's sockets | held |
| H6 | For Apple's tools the nearest non-Apple ancestor decides | **wrong**, one ad-hoc ancestor further up is enough, 40 of 40 |

17 of 280 granted reads fell under the 90% line set for "full", 16 of them UDP. They delivered 68% to 90%, far from the withheld reads, and are counted as granted.

The trial round is why the runner insists on `/usr/bin/python3`: started from Homebrew's Python, the experiment blinded its own `netstat`. The app-bundle row comes from a check added after a public report contradicted the first version of this table.

## Prior work

Apple hasn't documented the rule. [xymon#693](https://github.com/xymon-monitoring/xymon/pull/693) and [pugport#44](https://github.com/pugport/pugport/pull/44) each isolated the ancestor rule for `netstat` on one Mac, on 27.0.1 and 27.2.1. [tattle#2](https://github.com/eladefrati/tattle/issues/2) found the app-bundle exception. Other reports blame a missing entitlement, development signing or Local Network privacy. This adds a repeated design that crosses caller with parent, which reconciles them, plus the check across common developer tools and the detection margin.

## Limits

One Mac and one OS build. Root, Apple Development certificates and other macOS versions weren't tested. The macOS 27 kernel source isn't public, and the filter is absent from the [published macOS 26 source](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/bsd/netinet/in_pcblist.c), so this describes behaviour, not code. Which property of an app bundle earns the exception was left open on purpose. No way around the restriction was tried.

## Reproduce

```
./reproduce.sh
```

Needs macOS 27 and the Xcode command line tools. Blender supplies the Developer ID signed caller, and that row is skipped without it. `python3 analyze.py` recomputes the tables from the recorded counts on any machine. The recordings hold counts only, no addresses or process names.
