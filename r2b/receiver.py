# SPDX-License-Identifier: GPL-3.0-or-later
"""Receive a dump from Roblox Studio and save it as <name>.json (plain Python, no Blender needed).

dump_scene.luau sends the JSON in pieces, each one a POST to  http://127.0.0.1:<port>/<name>/<k>/<n>
with the raw text of piece k of n as the body. When all n pieces have arrived they are joined, parsed
and saved. The server listens on 127.0.0.1 only.

If HTTP is not available, the script can print the same pieces to Studio's Output instead, as lines
    RBX2B <name> <k>/<n> <length> <text>
Copy the Output into a text file and rebuild the dump with join_log().
"""
import http.server
import json
import re
import threading
from pathlib import Path

MAX_BODY = 64 * 1024 * 1024
NAME_OK = re.compile(r"[^A-Za-z0-9_.-]")
LOG_LINE = re.compile(rb"RBX2B (\S+) (\d+)/(\d+) (\d+) ")


def safe_name(name):
    name = NAME_OK.sub("_", name)[:80].strip(".")
    return name or "scene"


def _save(out_dir, name, pieces, n):
    """pieces[k] are bytes: a piece may end inside a UTF-8 character only if the sender split it there."""
    text = b"".join(pieces[k] for k in range(1, n + 1)).decode("utf-8")
    dump = json.loads(text)                       # refuse anything that is not JSON
    if not isinstance(dump, dict) or dump.get("format") != "rbx-dump-1":
        raise ValueError("not an rbx-dump-1 file")
    path = Path(out_dir) / f"{safe_name(name)}.json"
    tmp = path.with_suffix(".json.part")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)
    return path, len(dump.get("parts", []))


def _log(msg):
    print(msg, flush=True)


def make_handler(out_dir, log=_log):
    pending = {}
    lock = threading.Lock()

    class Handler(http.server.BaseHTTPRequestHandler):
        def _reply(self, code, msg):
            body = msg.encode()
            self.send_response(code)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            bits = self.path.strip("/").split("/")
            n_len = int(self.headers.get("Content-Length") or 0)
            if len(bits) != 3 or not bits[1].isdigit() or not bits[2].isdigit() or not 0 < n_len <= MAX_BODY:
                return self._reply(400, "expected POST /<name>/<k>/<n> with a body")
            name, k, n = safe_name(bits[0]), int(bits[1]), int(bits[2])
            if not 1 <= k <= n <= 10000:
                return self._reply(400, f"bad piece {k}/{n}")
            text = self.rfile.read(n_len)
            with lock:
                got = pending.setdefault((name, n), {})
                got[k] = text
                if len(got) < n:
                    return self._reply(200, f"{name}: piece {k}/{n}")
                del pending[(name, n)]
            try:
                path, parts = _save(out_dir, name, got, n)
            except ValueError as e:              # JSONDecodeError and UnicodeDecodeError are ValueErrors
                log(f"refused {name}: {e}")
                return self._reply(400, f"refused: {e}")
            msg = f"saved {path} ({parts} parts)"
            log(msg)
            return self._reply(200, msg)

        def log_message(self, *args):
            pass

    return Handler


def serve(out_dir=".", port=34873, host="127.0.0.1"):
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    server = http.server.ThreadingHTTPServer((host, port), make_handler(out_dir))
    _log(f"listening on http://{host}:{server.server_address[1]}/ , saving dumps to {Path(out_dir).resolve()}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def join_log(log_text, out_dir="."):
    """Rebuild every dump found in a copied Output log. Returns the saved paths.
    The length on each line counts bytes, so pieces are cut from the UTF-8 encoded line."""
    found = {}
    for line in log_text.splitlines():
        raw = line.encode("utf-8")
        m = LOG_LINE.search(raw)
        if not m:
            continue
        name, k, n, length = m.group(1).decode(), int(m.group(2)), int(m.group(3)), int(m.group(4))
        text = raw[m.end(): m.end() + length]
        if len(text) != length:
            raise ValueError(f"{name} piece {k}/{n} is cut short ({len(text)} of {length} characters)")
        found.setdefault((name, n), {})[k] = text
    saved = []
    for (name, n), pieces in found.items():
        missing = [k for k in range(1, n + 1) if k not in pieces]
        if missing:
            raise ValueError(f"{name}: missing piece(s) {missing[:10]} of {n}")
        saved.append(_save(out_dir, name, pieces, n)[0])
    return saved
