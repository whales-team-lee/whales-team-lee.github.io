"""조작법 화면용 게임 캡처: 헤드리스 크롬을 DevTools 프로토콜로 조종해 휴대폰 크기(375×812, 2배)로 찍는다 (표준 라이브러리만)
사용: python3 -I tools/guide/shots.py <출력폴더>  → s1.png(지도) s2.png(강의실 입장 물어보기). 미리보기 서버 필요"""
import sys, os, json, time, socket, base64, subprocess, tempfile, urllib.request, struct

OUT = sys.argv[1]
CH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PORT = 9333
ud = tempfile.mkdtemp()
proc = subprocess.Popen([CH, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--remote-debugging-port={PORT}",
                         f"--user-data-dir={ud}", "--window-size=375,812", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(50):
    try:
        tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")); break
    except Exception:
        time.sleep(.2)
ws_url = [t for t in tabs if t["type"] == "page"][0]["webSocketDebuggerUrl"]


class WS:
    def __init__(s, url):
        host, path = url[5:].split("/", 1); h, p = host.split(":")
        s.k = socket.create_connection((h, int(p)))
        key = base64.b64encode(os.urandom(16)).decode()
        s.k.send(f"GET /{path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        buf = b""
        while b"\r\n\r\n" not in buf: buf += s.k.recv(4096)
        s.buf = buf.split(b"\r\n\r\n", 1)[1]; s.id = 0

    def _read(s, n):
        while len(s.buf) < n: s.buf += s.k.recv(1 << 20)
        d, s.buf = s.buf[:n], s.buf[n:]; return d

    def send(s, method, **params):
        s.id += 1; data = json.dumps({"id": s.id, "method": method, "params": params}).encode()
        hdr = bytearray([0x81]); m = os.urandom(4); L = len(data)
        if L < 126: hdr.append(0x80 | L)
        elif L < 65536: hdr += bytes([0x80 | 126]) + struct.pack(">H", L)
        else: hdr += bytes([0x80 | 127]) + struct.pack(">Q", L)
        s.k.send(bytes(hdr) + m + bytes(b ^ m[i % 4] for i, b in enumerate(data)))
        while True:
            b0, b1 = s._read(2); L = b1 & 127
            if L == 126: L = struct.unpack(">H", s._read(2))[0]
            elif L == 127: L = struct.unpack(">Q", s._read(8))[0]
            msg = json.loads(s._read(L))
            if msg.get("id") == s.id: return msg.get("result", msg)


w = WS(ws_url)
w.send("Emulation.setDeviceMetricsOverride", width=375, height=812, deviceScaleFactor=2, mobile=True)
w.send("Emulation.setTouchEmulationEnabled", enabled=True)
w.send("Page.enable")
w.send("Page.navigate", url="http://127.0.0.1:8123/tools/guide/seed.html"); time.sleep(1.5)
ev = lambda js: w.send("Runtime.evaluate", expression=js, awaitPromise=True, returnByValue=True)


def shot(name, setup, wait=2.0):
    ev(setup); time.sleep(wait)
    r = w.send("Page.captureScreenshot", format="png")
    open(os.path.join(OUT, name), "wb").write(base64.b64decode(r["data"])); print("saved", name)


w.send("Page.navigate", url="http://127.0.0.1:8123/index.html?shot=" + str(int(time.time()))); time.sleep(9)
HIDE = "document.querySelectorAll('.toast,#toast').forEach(e=>e.style.display='none');"
# 1) 지도: 캐릭터 가운데 (누르면 걷기 · 끌기 · 확대 · 행동 버튼 카드 공용)
shot("s1.png", "(async()=>{const P=window.__demo.P;P.x=24.2;P.y=63.5;P.path=[];P.dir='down';" + HIDE + "})()")
# 2) 강의실 입구 위: 입장 물어보기 창
shot("s2.png", "(async()=>{const P=window.__demo.P;P.x=21.6;P.y=55.1;P.path=[[18.84,55.1]];" + HIDE + "})()", 2.5)
w.send("Browser.close"); proc.wait(timeout=10)
