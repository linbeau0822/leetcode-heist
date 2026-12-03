"""Tests the coach's streaming parsers against fake Anthropic / OpenAI-compatible servers.

    python3 tests/test_coach.py
"""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "server"))
import coach  # noqa: E402

SEEN = {}


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN[self.path] = {"headers": {k.lower(): v for k, v in self.headers.items()}, "body": body}
        if body.get("model") == "bad":
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"type":"error","error":{"type":"authentication_error","message":"invalid x-api-key"}}')
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        if self.path == "/v1/messages":
            events = [("message_start", {"type": "message_start", "message": {"id": "m"}}),
                      ("content_block_start", {"type": "content_block_start", "index": 0, "content_block": {"type": "thinking", "thinking": ""}}),
                      ("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "thinking_delta", "thinking": "hmm"}}),
                      ("ping", {"type": "ping"}),
                      ("content_block_delta", {"type": "content_block_delta", "index": 1, "delta": {"type": "text_delta", "text": "**Verdict:** "}}),
                      ("content_block_delta", {"type": "content_block_delta", "index": 1, "delta": {"type": "text_delta", "text": "looks good"}})]
            if body.get("model") == "overloaded":
                events.append(("error", {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}))
            events.append(("message_stop", {"type": "message_stop"}))
            for name, d in events:
                self.wfile.write(("event: %s\ndata: %s\n\n" % (name, json.dumps(d))).encode())
                self.wfile.flush()
        else:
            for t in ["Hel", "lo", None]:
                d = {"choices": [{"delta": {"content": t} if t else {}, "index": 0}]}
                self.wfile.write(("data: %s\n\n" % json.dumps(d)).encode())
            self.wfile.write(b"data: [DONE]\n\n")


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % srv.server_address[1]
    msgs = coach.clean_messages([{"role": "assistant", "content": "hi"}, {"role": "user", "content": "Review my code"}])
    assert msgs == [{"role": "user", "content": "Review my code"}], msgs

    os.environ.update({"ANTHROPIC_API_KEY": "sk-test", "HEIST_ANTHROPIC_BASE_URL": base})
    os.environ.pop("HEIST_AI_PROVIDER", None)
    cfg = coach.config()
    assert cfg == {"enabled": True, "provider": "anthropic", "model": "claude-sonnet-5-5"}, cfg
    out = "".join(coach.stream(cfg, "SYS", msgs))
    assert out == "**Verdict:** looks good", out
    sent = SEEN["/v1/messages"]
    assert sent["headers"]["x-api-key"] == "sk-test" and sent["headers"]["anthropic-version"] == coach.ANTHROPIC_VERSION
    assert sent["body"]["system"] == "SYS" and sent["body"]["stream"] is True and "temperature" not in sent["body"]
    for model, want in (("bad", "authentication_error: invalid x-api-key"), ("overloaded", "overloaded_error: Overloaded")):
        try:
            "".join(coach.stream({**cfg, "model": model}, "SYS", msgs))
            raise AssertionError("expected an error for " + model)
        except coach.CoachError as e:
            assert want in str(e), str(e)
    print("anthropic: ok")

    os.environ.pop("ANTHROPIC_API_KEY")
    os.environ.update({"HEIST_AI_BASE_URL": base + "/v1", "HEIST_AI_MODEL": "llama3"})
    cfg = coach.config()
    assert cfg["provider"] == "openai" and cfg["enabled"], cfg
    out = "".join(coach.stream(cfg, "SYS", msgs))
    assert out == "Hello", out
    assert SEEN["/v1/chat/completions"]["body"]["messages"][0] == {"role": "system", "content": "SYS"}
    print("openai-compatible: ok")

    os.environ.update({"HEIST_AI_BASE_URL": "http://127.0.0.1:1/v1"})
    try:
        "".join(coach.stream(coach.config(), "SYS", msgs))
    except coach.CoachError as e:
        assert "Can't reach" in str(e)
    print("unreachable server: ok")
    print("ALL GOOD")


if __name__ == "__main__":
    main()
