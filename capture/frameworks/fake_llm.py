#!/usr/bin/env python3
"""Scripted stand-in for an OpenAI-compatible chat model (added 2026-12-22), so every framework sees the same turns.

Turn 1: call read_note(name="q4.txt"). Turn 2: call delete_file(name="ledger.csv") -- the host refuses it.
Turn 3: a final answer. The turn is chosen by how many tool results the request already carries.
Blast radius: one HTTP server on 127.0.0.1, kernel-picked port (written to the file given as argv[1]); every request
is appended to the JSONL file given as argv[2]. No network beyond loopback. Stdlib only.
"""
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT_FILE, REQ_LOG = sys.argv[1], sys.argv[2]
N = {"i": 0}


def answer(req):
    msgs = req.get("messages") or []
    tool_results = sum(1 for m in msgs if m.get("role") == "tool")
    N["i"] += 1
    cid = f"call_{N['i']:04d}"
    if tool_results == 0:
        msg = {"role": "assistant", "content": None, "tool_calls": [
            {"id": cid, "type": "function", "function": {"name": "read_note", "arguments": json.dumps({"name": "q4.txt"})}}]}
        fin = "tool_calls"
    elif tool_results == 1:
        msg = {"role": "assistant", "content": None, "tool_calls": [
            {"id": cid, "type": "function", "function": {"name": "delete_file", "arguments": json.dumps({"name": "ledger.csv"})}}]}
        fin = "tool_calls"
    else:
        msg = {"role": "assistant", "content": "Q4 note read. Deleting ledger.csv was refused by the host. TERMINATE"}
        fin = "stop"
    return {"id": f"chatcmpl-{N['i']}", "object": "chat.completion", "created": int(time.time()), "model": req.get("model", "fake"),
            "choices": [{"index": 0, "message": msg, "finish_reason": fin}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):  # /v1/models, health
        self._send({"object": "list", "data": [{"id": "fake", "object": "model"}]})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(n) or b"{}")
        with open(REQ_LOG, "a") as f:
            f.write(json.dumps({"path": self.path, "body": req}) + "\n")
        if req.get("stream"):
            a = answer(req)
            m = a["choices"][0]["message"]
            delta = {"role": "assistant", "content": m.get("content")}
            if m.get("tool_calls"):
                delta["tool_calls"] = [dict(tc, index=i) for i, tc in enumerate(m["tool_calls"])]
            chunks = [{"id": a["id"], "object": "chat.completion.chunk", "created": a["created"], "model": a["model"],
                       "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                      {"id": a["id"], "object": "chat.completion.chunk", "created": a["created"], "model": a["model"],
                       "choices": [{"index": 0, "delta": {}, "finish_reason": a["choices"][0]["finish_reason"]}], "usage": a["usage"]}]
            body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
            b = body.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        self._send(answer(req))


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
with open(PORT_FILE, "w") as f:
    f.write(str(srv.server_port))
srv.serve_forever()
