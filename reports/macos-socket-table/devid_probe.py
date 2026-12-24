"""Runs inside a Developer ID signed host (Blender's Python): same counts as probe.c, pcblist_n only."""

import base64
import ctypes
import json
import socket
import struct
import subprocess

libc = ctypes.CDLL(None, use_errno=True)
held = [socket.create_server(("127.0.0.1", 0)) for _ in range(2)]
udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp.bind(("127.0.0.1", 0))
ports = {s.getsockname()[1] for s in [*held, udp]}


def read(name):
    n = ctypes.c_size_t(0)
    if libc.sysctlbyname(name.encode(), None, ctypes.byref(n), None, 0):
        return -1, b""
    n.value += n.value // 4 + 65536
    buf = ctypes.create_string_buffer(n.value)
    rc = libc.sysctlbyname(name.encode(), buf, ctypes.byref(n), None, 0)
    return rc, buf.raw[: n.value] if not rc else b""


out = {}
for name in (
    "net.inet.tcp.pcblist_n",
    "net.inet.udp.pcblist_n",
    "net.local.stream.pcblist_n",
    "net.local.dgram.pcblist_n",
):
    rc, b = read(name)
    at, records, own = (struct.unpack_from("<I", b)[0] if b else 0), 0, 0
    while at + 8 <= len(b):
        size, kind = struct.unpack_from("<II", b, at)
        if size < 8 or (size == 24 and len(b) - at <= 31):
            break
        if kind in (0x10, 0x200):
            records += 1
            own += kind == 0x10 and struct.unpack_from(">H", b, at + 18)[0] in ports
        at += (size + 7) & ~7
    announced = struct.unpack_from("<I", b, 4)[0] if b else 0
    out[name] = {
        "rc": rc,
        "errno": 0,
        "announced": announced,
        "delivered": records,
        "own": own if "inet" in name else -1,
    }
print("PROBE" + json.dumps(out))
# The same signed program starting Apple's sysctl; the runner parses the bytes.
for name in ("net.inet.tcp.pcblist_n", "net.inet.udp.pcblist_n"):
    raw = subprocess.run(["/usr/sbin/sysctl", "-b", name], capture_output=True, check=True).stdout
    print("CHILD" + name + " " + base64.b64encode(raw).decode())
