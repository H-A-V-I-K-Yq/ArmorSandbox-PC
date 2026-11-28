#!/usr/bin/env python3
"""Drive the game UI headlessly (Edge + CDP) for automated in-game checks.

Screenshots land in %TEMP%\\cdp-shots unless CDP_SHOTS points elsewhere.
"""
import base64, json, os, socket, struct, subprocess, sys, time, urllib.request

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PORT = 9351
OUT = os.environ.get("CDP_SHOTS") or os.path.join(os.environ.get("TEMP", "."), "cdp-shots")


class WS:
    def __init__(self, url):
        hostport, path = url[5:].split("/", 1)
        host, port = hostport.split(":")
        self.sock = socket.create_connection((host, int(port)), timeout=120)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET /{path} HTTP/1.1\r\nHost: {hostport}\r\nUpgrade: websocket\r\n"
                           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                           f"Sec-WebSocket-Version: 13\r\n\r\n").encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.sock.recv(4096)
        assert b"101" in buf.split(b"\r\n")[0], buf

    def send(self, text):
        data = text.encode()
        hdr = bytearray([0x81]); n = len(data)
        if n < 126: hdr.append(0x80 | n)
        elif n < 65536: hdr.append(0x80 | 126); hdr += struct.pack(">H", n)
        else: hdr.append(0x80 | 127); hdr += struct.pack(">Q", n)
        mask = os.urandom(4); hdr += mask
        self.sock.sendall(bytes(hdr) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _read(self, n):
        buf = b""
        while len(buf) < n:
            c = self.sock.recv(n - len(buf))
            if not c: raise ConnectionError("closed")
            buf += c
        return buf

    def recv(self):
        while True:
            b1, b2 = self._read(2); op, ln = b1 & 0x0F, b2 & 0x7F
            if ln == 126: ln = struct.unpack(">H", self._read(2))[0]
            elif ln == 127: ln = struct.unpack(">Q", self._read(8))[0]
            p = self._read(ln)
            if op == 0x1: return p.decode()
            if op == 0x8: raise ConnectionError("closed")
            if op == 0x9: self.sock.sendall(bytes([0x8A, 0x80]) + os.urandom(4))


class CDP:
    def __init__(self, url):
        self.ws = WS(url); self.i = 0

    def call(self, method, params=None):
        self.i += 1; mid = self.i
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg: raise RuntimeError(msg["error"])
                return msg.get("result", {})

    def js(self, expr):
        r = self.call("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True})
        if "exceptionDetails" in r:
            raise RuntimeError(str(r["exceptionDetails"])[:300])
        return r.get("result", {}).get("value")

    def click(self, x, y):
        self.call("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y, "button": "none"})
        self.call("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "clickCount": 1})
        time.sleep(0.05)
        self.call("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left", "clickCount": 1})

    def drag(self, x1, y1, x2, y2):
        self.call("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x1, "y": y1, "button": "none"})
        self.call("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x1, "y": y1, "button": "left", "clickCount": 1})
        for k in range(1, 11):
            self.call("Input.dispatchMouseEvent", {"type": "mouseMoved", "button": "left",
                                                   "x": x1 + (x2 - x1) * k / 10, "y": y1 + (y2 - y1) * k / 10})
            time.sleep(0.04)
        self.call("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x2, "y": y2, "button": "left", "clickCount": 1})

    def shot(self, name):
        s = self.call("Page.captureScreenshot", {"format": "png"})
        os.makedirs(OUT, exist_ok=True)
        path = os.path.join(OUT, name + ".png")
        open(path, "wb").write(base64.b64decode(s["data"]))
        print("shot", path)


def target_url(port):
    for _ in range(80):
        try:
            for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1)):
                if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                    return t["webSocketDebuggerUrl"]
        except Exception:
            pass
        time.sleep(0.25)
    raise RuntimeError("no target")


# ---------- UI helpers (run inside the page) ----------
FIND_VISIBLE = """
window.__find = (txt, contains, topLimit) => {
  const els = [...document.querySelectorAll('button,div,span,a,li')];
  const hits = els.filter(e => {
    const t = (e.textContent || '').trim();
    const r = e.getBoundingClientRect();
    if (r.width < 8 || r.height < 4) return false;
    if (r.top < 0 || r.left < 0 || r.bottom > innerHeight + 1) return false;
    if (topLimit != null && r.top > topLimit) return false;
    return contains ? t.includes(txt) : t === txt;
  });
  hits.sort((a, b) => a.textContent.length - b.textContent.length);
  const e = hits[0];
  if (!e) return null;
  const r = e.getBoundingClientRect();
  return {x: r.left + r.width / 2, y: r.top + r.height / 2, txt: e.textContent.trim().slice(0, 24)};
};
"""


def click_text(cdp, txt, contains=False, top=None, wait=1.0):
    pos = cdp.js("(()=>{%s return __find(%s,%s,%s)})()" % (FIND_VISIBLE, json.dumps(txt), str(contains).lower(),
                                                           "null" if top is None else top))
    if not pos:
        print("  ! not found:", txt)
        return False
    cdp.click(pos["x"], pos["y"])
    time.sleep(wait)
    print("  click %r -> %s" % (pos["txt"], pos))
    return True



def click_button(cdp, txt, contains=True, wait=1.2):
    """Scroll the button into view, then click its centre."""
    pos = cdp.js("""(async () => {
      const t = %s;
      const els = [...document.querySelectorAll('button,a,div,span')].filter(e => {
        const tx = (e.textContent || '').trim();
        return tx.includes(t) && tx.length < 60;
      });
      if (!els.length) return null;
      els.sort((a, b) => a.textContent.length - b.textContent.length);
      const el = els[0];
      el.scrollIntoView({block: 'center'});
      await new Promise(r => setTimeout(r, 350));
      const r = el.getBoundingClientRect();
      if (r.width < 8) return null;
      return {x: r.left + r.width / 2, y: r.top + r.height / 2, txt: el.textContent.trim().slice(0, 30)};
    })()""" % json.dumps(txt))
    if not pos:
        print("  ! button not found:", txt)
        return False
    cdp.click(pos["x"], pos["y"])
    time.sleep(wait)
    print("  button %r -> %s" % (pos["txt"], pos))
    return True


def select_material(cdp, needle):
    pos = cdp.js("""(async () => {
      const sc = [...document.querySelectorAll('div')]
        .filter(d => d.scrollHeight > d.clientHeight + 20 && d.clientHeight > 120 && d.textContent.includes('空（擦除）'))[0];
      if (!sc) return null;
      const box = sc.getBoundingClientRect();
      const raf = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
      const chip = () => [...document.querySelectorAll('button')]
        .filter(e => e.textContent.trim().includes(%s) && e.getBoundingClientRect().width > 20)[0];
      for (let k = 0; k < 8 && sc; k++) {
        const el = chip();
        if (el) {
          const r = el.getBoundingClientRect();
          if (r.top > box.top + 4 && r.bottom < box.bottom - 4)
            return {x: r.left + r.width / 2, y: r.top + r.height / 2, txt: el.textContent.trim()};
          sc.scrollTop += (r.top + r.height / 2) - (box.top + box.height / 2);
        }
        await raf();
      }
      return null;
    })()""" % json.dumps(needle))
    if not pos:
        print("  ! material not found:", needle)
        return False
    cdp.click(pos["x"], pos["y"])
    time.sleep(1.0)
    print("  material", pos["txt"])
    return True


def canvas_drag(cdp, f1, f2, f3, f4):
    r = cdp.js("""(() => {
      const cs = [...document.querySelectorAll('canvas')].map(c => c.getBoundingClientRect())
        .filter(r => r.width > 200 && r.height > 200).sort((a, b) => b.width * b.height - a.width * a.height);
      if (!cs.length) return null;
      const r = cs[0];
      return {x1: r.left + %f * r.width, y1: r.top + %f * r.height, x2: r.left + %f * r.width, y2: r.top + %f * r.height};
    })()""" % (f1, f2, f3, f4))
    if not r:
        print("  ! no canvas")
        return False
    cdp.drag(r["x1"], r["y1"], r["x2"], r["y2"])
    time.sleep(1.0)
    return True


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:43210/"
    prof = os.path.join(os.environ.get("TEMP", "."), "edge-spear-prof")
    proc = subprocess.Popen([EDGE, "--headless=new", "--no-sandbox", "--use-angle=swiftshader",
                             "--enable-unsafe-swiftshader", "--disable-extensions", "--no-first-run",
                             "--window-size=1440,1000", f"--remote-debugging-port={PORT}",
                             f"--user-data-dir={prof}", url],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        cdp = CDP(target_url(PORT))
        cdp.call("Runtime.enable")
        time.sleep(8)

        click_text(cdp, "开始游戏", contains=True)
        click_text(cdp, "跳过", contains=False, top=650)
        click_text(cdp, "建造", contains=False, top=80)

        # --- projectile: thin long bar of Longinus ---
        select_material(cdp, "Longinus")
        click_text(cdp, "矩形", contains=False, top=260)
        canvas_drag(cdp, 0.42, 0.46, 0.62, 0.475)
        cdp.shot("p1_projectile")

        # --- target: a thick steel plate ---
        click_text(cdp, "目标", contains=False, top=110)
        select_material(cdp, "低碳钢")
        click_text(cdp, "矩形", contains=False, top=260)
        canvas_drag(cdp, 0.42, 0.40, 0.55, 0.56)
        cdp.shot("p2_target")

        click_text(cdp, "弹药", contains=False, top=80)
        click_button(cdp, "保存并在模拟器中测试")
        time.sleep(3)
        cdp.shot("p3_sim")

        click_button(cdp, "发射")
        time.sleep(2.5)
        cdp.shot("p4_fire_2s")
        time.sleep(4)
        cdp.shot("p5_fire_6s")
        time.sleep(4)
        cdp.shot("p6_fire_10s")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    main()
