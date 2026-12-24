# Pre-registration: who may read the macOS 27 socket table

Written 2026-12-23, before any counted run.

## Already known

- An ordinary binary on macOS 27.2 got a socket table with a header and no records, return code 0 (recorded in fortunexbt/bollard c1d8e5f, 2026-11-09).
- One uncounted look on macOS 27.3.1 today: a locally built program read a TCP header announcing 585 sockets and received one record, its own listener. `netstat` in the same shell printed the full list.
- Public reports disagree about the rule. "Empty for development-signed builds, release not affected" (eladefrati/tattle#2), "limited to the caller's own sockets" (esuEdu/wraith#67), "needs an entitlement" (tattle#2), "a platform binary whose non-platform ancestors are all Apple or Developer ID signed" (doronz88/pymobiledevice3#2078), "any process tree rooted in a non-platform binary, on 26.x" (cisco-ai-defense/defenseclaw#1426).

## Question

Which of caller signature, caller entitlement and parent process decides how many records `net.inet.{tcp,udp}.pcblist*` returns, and does the call signal that records were withheld?

## Design

Full factorial on one Mac, 20 rounds, cell order shuffled in each round with seed 20261223.

- Caller: ad-hoc signed C program; Developer ID signed and notarized program (Blender's bundled Python calling `sysctlbyname`); `/usr/sbin/sysctl` (Apple platform binary, no network entitlement); `/usr/sbin/netstat` (Apple platform binary holding `com.apple.private.network.statistics`).
- Launcher: direct from a shell whose non-Apple ancestors are all Developer ID signed; or the same with one ad-hoc signed launcher that forks, execs and waits.
- Tables: TCP and UDP, each as `pcblist`, `pcblist64`, `pcblist_n`. Unix-domain `net.local.stream.pcblist_n` as a control table.

Outcome per read: return code, socket count announced in the header, records delivered. A read is **full** when delivered is at least 90% of announced, **own-only** when every delivered record is a socket the caller opened, **empty** at zero. netstat prints text, so its rows are compared with the count announced to the ad-hoc program in the same round.

Scope test: the ad-hoc program opens 2 listeners and a child of the same binary opens 3. Which of the 5 does the parent see?

Detection test: how often does "announced in header is greater than delivered" identify a truncated read?

## Predictions

- H1. The ad-hoc caller gets own-only reads for all six TCP and UDP tables, return code 0, in every round.
- H2. The Developer ID caller is also truncated.
- H3. `sysctl` and `netstat` are full from the shell and truncated under the ad-hoc launcher, so ancestry matters and the entitlement alone does not protect netstat.
- H4. The Unix-domain table is full for every caller.
- H5. The parent sees its own 2 listeners and not the child's 3.

Any cell that is not the same in all 20 rounds is reported as unstable. Outcomes are deterministic policy decisions, so exact counts are reported, with a Wilson interval on the per-cell rate.

## What would change the conclusion

A full read by any ad-hoc or Developer ID caller, or a full netstat read under the ad-hoc launcher.

## Not done

No attempt to get around the restriction. No timing. One Mac and one OS build. No connection details are stored, only counts.

## Amendment 1 (2026-12-23, after one uncounted trial round, before the counted run)

The trial round showed three things that change the design. Its rows are discarded.

1. The runner was started with a Homebrew Python, which is ad-hoc signed, so every "shell" cell already had an ad-hoc ancestor and `netstat` came back empty there too. The runner now has to be `/usr/bin/python3`, and it refuses to start if any ancestor is neither Apple nor Developer ID signed.
2. The Developer ID program got a full table even under the ad-hoc launcher, so H2 looks wrong. New cells separate two readings of the ancestry rule for Apple tools: "all non-Apple ancestors must be Developer ID signed" and "the nearest non-Apple ancestor decides". In the new cells the Developer ID program starts `sysctl`, once from the shell and once under the ad-hoc launcher. **H6:** both are full, so the nearest one decides. If the second is empty, all ancestors count.
3. The Unix-domain header counts stream and datagram sockets together, so the control now reads `net.local.stream.pcblist_n` and `net.local.dgram.pcblist_n` and compares their sum with the announced count.

H1 to H5 stand as written, including H2, and will be scored as written.

## Amendment 2 (2026-12-23, after the 20 counted rounds, exploratory)

The counted run refuted H2 and H6: a Developer ID program reads everything whoever started it, and Apple's tools read nothing if any non-Apple ancestor is ad-hoc signed. `tools.py` checks what that does to tools developers use. One uncounted look gave zero netstat rows under Homebrew's tmux, bash, node and python3, and about 400 under the official Node and Bun builds. The counted check runs each installed tool 10 times in shuffled order and records the rows printed by `netstat -an -p tcp` and by `lsof -nP -iTCP` when that tool is the parent. Prediction: signature alone splits the results, and `lsof` keeps working under every parent because it reads descriptors through libproc.

## Amendment 3 (2026-12-23, before running it)

A search for prior work found reports the first search missed. xymon-monitoring/xymon#693 and pugport/pugport#44 each isolated the ancestor rule for netstat on one Mac. The correction on eladefrati/tattle#2 (macOS 27.0.1) reports that an ad-hoc signed app **bundle** reads the full table where the same code as a bare executable gets nothing. If that holds here, "ad-hoc signed programs see only their own sockets" is wrong as stated. `bundle.py` wraps the same probe in an `.app` with an `Info.plist` and bundle identifier, signed ad hoc with and without the hardened runtime, and runs its binary from the shell, under the ad-hoc launcher, and as the parent of `sysctl`. 20 rounds, shuffled. No prediction: the two sources point opposite ways. The bare probe runs in the same rounds as the comparison.

## Amendment 4 (2026-12-23, after the first bundle run)

The first bundle run gave full reads for both bundle forms from the shell, 20/20 each, so the bundle exception is real on 27.3.1 too and the plain signing rule is wrong for bundles. In its "parent of sysctl" cell the parent was a helper inside the bundle, not the bundle's main executable, so that cell doesn't test bundles. It is replaced by a bundle whose main executable is the launcher. The whole bundle run is repeated with that one change, and only the repeat is reported. Which property of a bundle matters is left open on purpose: isolating it would amount to a recipe for getting around the restriction.
