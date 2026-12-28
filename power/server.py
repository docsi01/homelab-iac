#!/usr/bin/env python3
"""Password page behind the power button on Homepage. Runs on the Proxmox host.

It has no root rights: it only drops a request file, and systemd
(homelab-shutdown.path) starts the real shutdown script as root.
"""
import hashlib
import hmac
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = int(os.environ.get("PORT", "9102"))
HASH_FILE = Path(os.environ.get("HASH_FILE", "/etc/homelab-power/password"))
REQUEST = Path(os.environ.get("REQUEST_FILE", "/run/homelab-power/request"))
STATUS_DIR = Path(os.environ.get("STATUS_DIR", "/run/homelab-shutdown"))

login_lock = threading.Lock()

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Power off homelab</title>
<style>
  body { font: 16px system-ui, sans-serif; background: #18181b; color: #e4e4e7; margin: 0; }
  main { max-width: 30rem; margin: 10vh auto; padding: 0 1rem; }
  input, button { font: inherit; width: 100%; box-sizing: border-box; padding: .75rem; margin-top: .75rem;
                  border-radius: .5rem; border: 1px solid #52525b; background: #27272a; color: inherit; }
  button { cursor: pointer; }
  button.off { background: #b91c1c; border-color: #b91c1c; color: #fff; }
  button:disabled { opacity: .5; cursor: default; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; font-size: .85rem; background: #09090b;
        padding: .75rem; border-radius: .5rem; }
  a { color: #a1a1aa; }
</style></head><body><main>
<h1>Power off homelab</h1>
<p>Takes an etcd backup, then shuts down every VM and the Proxmox host. The NAS and router stay on.
   Turning it back on means pressing the button on the server.</p>
<form id="f">
  <input type="password" id="pw" placeholder="Password" aria-label="Password" autocomplete="current-password" required>
  <button class="off" value="go">Shut everything down</button>
  <button value="dry">Test run (changes nothing)</button>
</form>
<p id="msg" role="status"></p>
<pre id="log" hidden></pre>
<p><a href="http://homepage.home.arpa">Back to Homepage</a></p>
<script>
const $ = id => document.getElementById(id);
const buttons = document.querySelectorAll("button");
let timer, real = false;
const busy = on => buttons.forEach(b => b.disabled = on);
async function poll() {
  try {
    const s = await (await fetch("status", {cache: "no-store"})).json();
    if (s.log) { $("log").hidden = false; $("log").textContent = s.log; }
    if (s.state === "running" || s.state === "requested") return;
    clearInterval(timer); busy(false);
    $("msg").textContent = s.state === "ok" ? "Finished." : "It stopped with an error, see the log.";
  } catch (e) {
    if (real) $("msg").textContent = "Lost contact, which is expected: the cluster is going down. Give it a few minutes.";
  }
}
$("f").addEventListener("submit", async e => {
  e.preventDefault();
  const mode = e.submitter ? e.submitter.value : "dry";
  if (mode === "go" && !confirm("Really shut down the whole homelab?")) return;
  busy(true); $("msg").textContent = "Checking...";
  try {
    const r = await fetch("run", {method: "POST", headers: {"Content-Type": "application/json"},
                                  body: JSON.stringify({mode, password: $("pw").value})});
    const d = await r.json();
    if (!r.ok) { $("msg").textContent = d.error; busy(false); return; }
    real = mode === "go"; $("pw").value = "";
    $("msg").textContent = real ? "Shutting down..." : "Test run...";
    clearInterval(timer); timer = setInterval(poll, 1500);
  } catch (err) { $("msg").textContent = "Could not reach the server."; busy(false); }
});
</script></main></body></html>"""


def read(path):
    try:
        return path.read_text(errors="replace")
    except OSError:
        return ""


def password_ok(password):
    try:
        salt, digest = HASH_FILE.read_text().strip().split(":")
        got = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    except (OSError, ValueError):
        return False
    return hmac.compare_digest(got, bytes.fromhex(digest))


def state():
    if REQUEST.exists():
        return "requested"
    return read(STATUS_DIR / "state").strip() or "idle"


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def reply(self, code, body, kind="application/json"):
        data = (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self.reply(200, PAGE, "text/html")
        elif self.path == "/status":
            self.reply(200, {"state": state(), "log": read(STATUS_DIR / "log")})
        else:
            self.reply(404, {"error": "Not found"})

    def do_POST(self):
        if self.path != "/run":
            return self.reply(404, {"error": "Not found"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError
            body = json.loads(self.rfile.read(size))
            mode, password = body["mode"], body["password"]
            if mode not in ("go", "dry") or not isinstance(password, str):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            return self.reply(400, {"error": "Bad request"})
        # one attempt at a time, and a wrong one costs 2 seconds
        with login_lock:
            if not password_ok(password):
                time.sleep(2)
                self.log_message("wrong password")
                return self.reply(403, {"error": "Wrong password"})
            if state() in ("requested", "running"):
                return self.reply(409, {"error": "Already running"})
            tmp = REQUEST.with_suffix(".tmp")
            tmp.write_text(mode)
            tmp.rename(REQUEST)
        self.log_message("accepted: %s", mode)
        self.reply(202, {"ok": True})


if __name__ == "__main__":
    ThreadingHTTPServer(("", PORT), Handler).serve_forever()
