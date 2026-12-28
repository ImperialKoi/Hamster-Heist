"""Serves the game to browsers.   python serve.py [--port 8000] [--lan] [--open]

--open also opens it in your browser. Without --lan only this computer can connect. With --lan everyone on the local network can play and watch the training.
Works on any Python 3.8+, also on the Raspberry Pi. Training runs in runs/ can be read (never changed) by the page:

    /runs/                        [{"name", "changed", "status"}, ...] newest first
    /runs/NAME/replays/           what replays/index.jsonl says about all records and the latest 300 others, newest first
    /runs/NAME/brains/            [{"file", "round", "stage", "elo", "decisions", "rules"}, ...] oldest first
    /runs/NAME/status.json | log.csv | replays/index.jsonl | replays/FOLDER/FILE.json | brains/FILE.brain
    ?from=BYTES                   only what was added to log.csv or index.jsonl after that position
"""
import argparse, collections, functools, glob, http.server, json, os, re, struct, urllib.parse, webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
FILE = re.compile(r"[\w-]+/(status\.json|log\.csv|replays/index\.jsonl|replays/[\w-]+/[\w-]+\.json|brains/[\w-]+\.brain)")


def list_runs(runs):
    out = []
    for d in glob.glob(os.path.join(runs, "*", "status.json")):
        try:
            with open(d, encoding="utf8") as f:
                out.append({"name": os.path.basename(os.path.dirname(d)), "changed": int(os.path.getmtime(d)), "status": json.load(f)})
        except (OSError, ValueError):
            pass                                                 # being written right now
    return sorted(out, key=lambda r: -r["changed"])


def list_brains(folder):
    out = []
    for p in sorted(glob.glob(os.path.join(folder, "*.brain"))):
        try:
            with open(p, "rb") as f:
                h = struct.unpack("<8s5ifqqQ", f.read(56))
        except (OSError, struct.error):
            continue
        if h[0] == b"HHBRAIN1":
            out.append({"file": os.path.basename(p), "round": h[7], "stage": h[5] + 1, "elo": round(h[6]), "decisions": h[8], "rules": f"{h[9]:012x}"})
    return sorted(out, key=lambda b: b["round"])


def list_replays(folder):
    regular, records = collections.deque(maxlen=300), collections.deque(maxlen=1500)   # after months there are tens of thousands
    try:
        with open(os.path.join(folder, "replays", "index.jsonl"), encoding="utf8", errors="replace") as f:
            for n, line in enumerate(f):
                (regular if '"why":"every' in line else records).append((n, line))
    except OSError:
        pass
    out = []
    for _, line in sorted([*regular, *records], reverse=True):
        try:
            out.append(json.loads(line))
        except ValueError:
            pass                                                 # the last line is being written right now
    return out


class Handler(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    runs = os.path.join(ROOT, "runs")
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm", ".glb": "model/gltf-binary",
                      ".json": "application/json", ".webp": "image/webp", ".ttf": "font/ttf", ".csv": "text/csv", ".jsonl": "text/plain", ".brain": "application/octet-stream"}

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        if url.path == "/runs/":
            return self.answer(json.dumps(list_runs(self.runs)).encode(), "application/json")
        if url.path.startswith("/runs/"):
            name = url.path[6:]
            if re.fullmatch(r"[\w-]+/brains/", name):
                return self.answer(json.dumps(list_brains(os.path.join(self.runs, name))).encode(), "application/json")
            if re.fullmatch(r"[\w-]+/replays/", name):
                return self.answer(json.dumps(list_replays(os.path.join(self.runs, name[:-9]))).encode(), "application/json")
            if FILE.fullmatch(name):
                try:
                    with open(os.path.join(self.runs, name), "rb") as f:
                        at = urllib.parse.parse_qs(url.query).get("from", ["0"])[0]
                        f.seek(int(at) if at.isdigit() else 0)
                        return self.answer(f.read(), self.guess_type(name))
                except OSError:
                    pass
            return self.send_error(404)
        super().do_GET()

    def answer(self, body, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404)

    def log_message(self, *a):
        pass


class Server(http.server.ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"                        # Windows would let two servers share one port, and mix them up
    request_queue_size = 128                                     # a browser asks for many files at once; a busy computer needs a moment for each


def server(port=8000, lan=False, web=os.path.join(ROOT, "web")):
    s = Server(("0.0.0.0" if lan else "127.0.0.1", port), functools.partial(Handler, directory=web))
    s.daemon_threads = True
    return s


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--lan", action="store_true", help="let other devices on your network connect")
    ap.add_argument("--open", action="store_true", help="open the game in the browser")
    a = ap.parse_args()
    for port in range(a.port, a.port + 10):
        try:
            s = server(port, a.lan)
            break
        except OSError:                                          # somebody else is using this one
            if port == a.port + 9:
                raise
    a.port = port
    with s:
        if a.open:
            webbrowser.open(f"http://localhost:{port}/")
        print(f"Hamster Heist: http://localhost:{a.port}" + ("   (other devices: http://<address of this computer>:%d)" % a.port if a.lan else "") + "\nCtrl+C stops it.", flush=True)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass
