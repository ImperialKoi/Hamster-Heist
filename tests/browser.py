"""Drives the installed Chrome headless over the DevTools protocol. Standard library only.

    with Browser(1280, 800) as b:
        b.goto("http://127.0.0.1:8000/")
        b.wait("window.ready === true")
        b.shot("out.png")

Uses its own profile under tmp/, never the user's. Console messages and page errors are collected in b.log.
"""
import base64, json, os, shutil, socket, struct, subprocess, tempfile, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROME = [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]


class WebSocket:
    def __init__(self, url):
        host, path = url[5:].split("/", 1)
        h, p = host.split(":")
        self.s = socket.create_connection((h, int(p)), 30)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(f"GET /{path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        self.buf = b""
        while b"\r\n\r\n" not in self.buf:
            self.buf += self.s.recv(4096)
        head, self.buf = self.buf.split(b"\r\n\r\n", 1)
        assert b" 101 " in head.split(b"\r\n")[0], head

    def _read(self, n):
        while len(self.buf) < n:
            d = self.s.recv(1 << 20)
            if not d:
                raise ConnectionError("browser closed the connection")
            self.buf += d
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, text):
        d = text.encode()
        mask = os.urandom(4)
        n = len(d)
        head = b"\x81" + (bytes([0x80 | n]) if n < 126 else b"\xfe" + struct.pack(">H", n) if n < 65536 else b"\xff" + struct.pack(">Q", n))
        k = (mask * (n // 4 + 1))[:n]
        self.s.sendall(head + mask + (int.from_bytes(d, "big") ^ int.from_bytes(k, "big")).to_bytes(n, "big"))

    def recv(self, timeout):
        self.s.settimeout(timeout)
        msg = b""
        while True:
            a, b = self._read(2)
            n = b & 127
            if n == 126: n = struct.unpack(">H", self._read(2))[0]
            elif n == 127: n = struct.unpack(">Q", self._read(8))[0]
            d = self._read(n)
            if a & 15 == 9: continue
            msg += d
            if a & 128: return msg.decode("utf8", "replace")


class Browser:
    def __init__(self, w=1280, h=800, gpu=True, scale=1):
        self.w, self.h, self.scale = w, h, scale
        self.log, self.id, self.gpu = [], 0, gpu

    def __enter__(self):
        base = os.path.join(ROOT, "tmp")
        os.makedirs(base, exist_ok=True)
        self.profile = tempfile.mkdtemp(prefix="chrome-", dir=base)
        exe = next(p for p in CHROME if os.path.exists(p))
        flags = ["--headless=new", "--remote-debugging-port=0", f"--user-data-dir={self.profile}", "--no-first-run", "--no-default-browser-check",
                 "--disable-extensions", "--disable-sync", "--disable-background-networking", "--disable-component-update", "--mute-audio", "--hide-scrollbars",
                 "--autoplay-policy=no-user-gesture-required", "--ignore-gpu-blocklist", f"--window-size={self.w},{self.h}", f"--force-device-scale-factor={self.scale}"]
        flags += ["--use-angle=d3d11"] if self.gpu else ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
        self.p = subprocess.Popen([exe, *flags, "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        f = os.path.join(self.profile, "DevToolsActivePort")
        t0 = time.time()
        while not (os.path.exists(f) and open(f).read().count("\n") >= 1):
            assert time.time() - t0 < 30, "Chrome did not start"
            time.sleep(0.05)
        port = open(f).read().split("\n")[0]
        tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
        self.ws = WebSocket(next(t for t in tabs if t["type"] == "page")["webSocketDebuggerUrl"])
        for d in ("Page", "Runtime", "Log"):
            self.cmd(d + ".enable")
        self.cmd("Emulation.setDeviceMetricsOverride", width=self.w, height=self.h, deviceScaleFactor=self.scale, mobile=False)
        return self

    def __exit__(self, *a):
        try:
            self.cmd("Browser.close")
        except Exception:
            pass
        try:
            self.p.wait(10)
        except subprocess.TimeoutExpired:
            self.p.kill()
        for _ in range(20):
            shutil.rmtree(self.profile, ignore_errors=True)
            if not os.path.exists(self.profile): break
            time.sleep(0.1)

    def _event(self, m):
        k, p = m.get("method"), m.get("params", {})
        if k == "Runtime.consoleAPICalled":
            self.log.append(f"[{p['type']}] " + " ".join(str(a.get("value", a.get("description", a.get("type")))) for a in p["args"]))
        elif k == "Runtime.exceptionThrown":
            d = p["exceptionDetails"]
            self.log.append("[exception] " + d.get("exception", {}).get("description", d.get("text", "")))
        elif k == "Log.entryAdded":
            self.log.append(f"[{p['entry']['level']}] {p['entry']['text']} {p['entry'].get('url', '')}")

    def cmd(self, method, timeout=60, **params):
        self.id += 1
        self.ws.send(json.dumps({"id": self.id, "method": method, "params": params}))
        end = time.time() + timeout
        while True:
            m = json.loads(self.ws.recv(max(0.01, end - time.time())))
            if m.get("id") == self.id:
                if "error" in m: raise RuntimeError(f"{method}: {m['error']}")
                return m["result"]
            self._event(m)

    def size(self, w, h):
        self.w, self.h = w, h
        self.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=self.scale, mobile=False)

    def goto(self, url):
        self.cmd("Page.navigate", url=url)

    def eval(self, js, timeout=60):
        r = self.cmd("Runtime.evaluate", timeout, expression=js, awaitPromise=True, returnByValue=True, userGesture=True)
        if "exceptionDetails" in r:
            d = r["exceptionDetails"]
            raise RuntimeError(d.get("exception", {}).get("description", d["text"]))
        return r["result"].get("value")

    def wait(self, cond, timeout=30):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                if self.eval(f"!!({cond})"): return
            except RuntimeError:
                pass
            time.sleep(0.05)
        raise TimeoutError(f"{cond}\n" + "\n".join(self.log[-15:]))

    def shot(self, path):
        d = self.cmd("Page.captureScreenshot", format="png")["data"]
        with open(path, "wb") as f:
            f.write(base64.b64decode(d))

    def key(self, code, down=True):
        special = {"Space": (" ", 32), "ShiftLeft": ("Shift", 16), "Escape": ("Escape", 27), "Enter": ("Enter", 13), "ArrowUp": ("ArrowUp", 38), "ArrowDown": ("ArrowDown", 40), "ArrowLeft": ("ArrowLeft", 37), "ArrowRight": ("ArrowRight", 39), "Tab": ("Tab", 9)}
        k, v = special.get(code, (code[-1].lower(), ord(code[-1])))
        self.cmd("Input.dispatchKeyEvent", type="keyDown" if down else "keyUp", code=code, key=k, windowsVirtualKeyCode=v, **({"text": k} if down and len(k) == 1 else {}))

    def click(self, x, y):
        for t in ("mousePressed", "mouseReleased"):
            self.cmd("Input.dispatchMouseEvent", type=t, x=x, y=y, button="left", clickCount=1)

    def errors(self):
        return [l for l in self.log if l.startswith(("[error]", "[exception]"))]


if __name__ == "__main__":
    with Browser(640, 400) as b:
        b.goto("data:text/html,<body style='background:teal'><h1>ok</h1><script>console.log('hi')</script>")
        b.wait("document.readyState==='complete'")
        print(b.eval("""(()=>{const c=document.createElement('canvas');const out={};for(const k of ['webgl2']){const g=c.getContext(k);const e=g&&g.getExtension('WEBGL_debug_renderer_info');out[k]=g?g.getParameter(e.UNMASKED_RENDERER_WEBGL):null}
            out.webgpu=!!navigator.gpu;return JSON.stringify(out)})()"""), b.log)
        b.shot(os.path.join(ROOT, "tmp", "smoke.png"))
