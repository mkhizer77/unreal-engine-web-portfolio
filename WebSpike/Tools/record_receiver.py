"""
Takes the recording the page makes of itself (shell/record.js, ?clean&record in the address) and writes it to a file:

  python3 Tools/record_receiver.py Saved/Recordings/full_run [port, 8912 unless given]

The page sends /start (the recording's kind), then /piece after /piece in order, then /done. The file is
<name>.mp4 or <name>.webm, by the kind. Only this machine can reach it.
"""
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

BASE = sys.argv[1] if len(sys.argv) > 1 else "recording"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8912
state = {"file": None, "path": "", "bytes": 0, "pieces": 0}


class Handler(BaseHTTPRequestHandler):
    def _ok(self, text=b"ok"):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)

    def do_OPTIONS(self):
        self._ok()

    def do_GET(self):
        self._ok(f"{state['path']} {state['pieces']} pieces {state['bytes']} bytes".encode())

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        if self.path == "/start":
            kind = body.decode("utf-8", "replace")
            if state["file"]:
                state["file"].close()
            state["path"] = BASE + (".mp4" if "mp4" in kind else ".webm")
            os.makedirs(os.path.dirname(os.path.abspath(state["path"])), exist_ok=True)
            state["file"] = open(state["path"], "wb")
            state["bytes"] = state["pieces"] = 0
            print("start", kind, "->", state["path"], flush=True)
        elif self.path == "/piece" and state["file"]:
            state["file"].write(body)
            state["file"].flush()
            state["bytes"] += len(body)
            state["pieces"] += 1
        elif self.path == "/done" and state["file"]:
            state["file"].close()
            state["file"] = None
            print("done", state["path"], state["pieces"], "pieces", state["bytes"], "bytes", flush=True)
        self._ok()

    def log_message(self, *a):
        pass


HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
