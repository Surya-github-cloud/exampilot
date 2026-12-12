"""A local stand-in for the Gemini REST endpoint, so the real SDK can be exercised offline."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class FakeGemini:
    def __init__(self):
        self.status, self.text, self.delay = 200, "hello", 0.0
        self.requests = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                owner.requests.append((self.path, dict(self.headers), json.loads(body)))
                time.sleep(owner.delay)
                if owner.status == 200:
                    payload = {"candidates": [{"content": {"role": "model",
                               "parts": [{"text": owner.text}]}, "finishReason": "STOP"}]}
                else:
                    payload = {"error": {"code": owner.status, "message": "nope", "status": "X"}}
                data = json.dumps(payload).encode()
                try:
                    self.send_response(owner.status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except OSError:
                    pass  # client gave up

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
