"""Serves the game to browsers.   python serve.py [--port 8000] [--lan]

Without --lan only this computer can connect. With --lan everyone on the local network can play.
"""
import argparse, functools, http.server, os

ROOT = os.path.dirname(os.path.abspath(__file__))


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".wasm": "application/wasm", ".glb": "model/gltf-binary", ".json": "application/json", ".webp": "image/webp"}

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--lan", action="store_true")
    a = ap.parse_args()
    with http.server.ThreadingHTTPServer(("0.0.0.0" if a.lan else "127.0.0.1", a.port), functools.partial(Handler, directory=os.path.join(ROOT, "web"))) as s:
        print(f"Hamster Heist: http://localhost:{a.port}", flush=True)
        s.serve_forever()
