#!/usr/bin/env python3
"""
Controle ZDP para Fire TV Stick via ADB.
Roda localmente no Android (Termux) e serve a interface em http://127.0.0.1:8765
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
import json
import subprocess
import re
import os

HOST = "127.0.0.1"
PORT = 8765
ADB = "adb"
DEVICE = None
DEFAULT_IP = "192.168.3.10"
PLUTO_URL = "https://pluto.tv/br/watch/live-tv/"

def connect_device(ip):
    """Conecta ao Fire TV no IP configurado e guarda o dispositivo ativo."""
    global DEVICE
    subprocess.run([ADB, "start-server"], capture_output=True, text=True)
    p = subprocess.run([ADB, "connect", ip + ":5555"], capture_output=True, text=True, timeout=12)
    out = (p.stdout or p.stderr).strip()
    ok = "connected" in out.lower() or "already connected" in out.lower()
    if ok:
        DEVICE = ip + ":5555"
    return ok, out

def run_adb(args, timeout=8):
    global DEVICE
    cmd = [ADB]
    if DEVICE:
        cmd += ["-s", DEVICE]
    cmd += args
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode == 0, (p.stdout or p.stderr).strip()
    except FileNotFoundError:
        return False, "ADB não encontrado. No Termux execute: pkg install android-tools"
    except subprocess.TimeoutExpired:
        return False, "Tempo esgotado ao falar com o Fire TV Stick."

def send_key(keycode):
    return run_adb(["shell", "input", "keyevent", str(keycode)])

# Pacotes conhecidos, em ordem de preferência, para cada nome de app.
PREFERRED_PACKAGES = {
    "netflix": ["com.netflix.ninja"],
    "youtube": ["com.google.android.youtube.tv", "com.amazon.firetv.youtube",
                "com.google.android.youtube.tvmusic"],
    "prime": ["com.amazon.amazonvideo.livingroom", "com.amazon.avod"],
    "amazon": ["com.amazon.amazonvideo.livingroom", "com.amazon.avod"],
    "disney": ["com.disney.disneyplus"],
    "pluto": ["tv.pluto.android"],
}
# Dicas para encontrar o pacote certo em cada marca de TV / Fire TV.
APP_HINTS = {
    "netflix": ["netflix"],
    "youtube": ["youtube"],
    "prime": ["amazonvideo", "avod", "primevideo"],
    "amazon": ["amazonvideo", "avod", "primevideo"],
    "disney": ["disney"],
    "pluto": ["pluto"],
    "spotify": ["spotify"],
    "globo": ["globo"],
    "record": ["record"],
    "sbt": ["sbt"],
}
GENERIC_WORDS = {"abrir", "abre", "abra", "iniciar", "inicie", "executar", "app",
                 "aplicativo", "o", "a", "os", "as", "de", "do", "da", "video",
                 "tv", "plus", "assistir", "assista"}

def word_list(value):
    return [w for w in re.sub(r"[^a-z0-9]+", " ", str(value).lower()).split() if w]

def installed_packages():
    ok, out = run_adb(["shell", "pm", "list", "packages"], timeout=12)
    if not ok:
        return [], out
    return [line.strip().split(":", 1)[1] for line in out.splitlines()
            if line.strip().startswith("package:")], ""

def resolve_package(name):
    """Encontra o pacote instalado que melhor corresponde ao nome falado/digitado."""
    words = word_list(name)
    hints = list(dict.fromkeys(h for w in words for h in APP_HINTS.get(w, [])))
    tokens = list(dict.fromkeys(w for w in words if len(w) >= 3 and w not in GENERIC_WORDS))
    pkgs, err = installed_packages()
    if err:
        return None, err
    installed = set(pkgs)
    preferred = []
    for w in words:
        if w in ("musica", "music"):
            preferred.append("com.google.android.youtube.tvmusic")
        preferred.extend(PREFERRED_PACKAGES.get(w, []))
    preferred = list(dict.fromkeys(preferred))
    for pkg in preferred:
        if pkg in installed:
            return pkg, ""
    lowered = [(p, p.lower().replace("_", ".")) for p in pkgs]
    for hint in hints:
        for pkg, low in lowered:
            if hint in low:
                return pkg, ""
    best, best_score = None, 0
    for pkg, low in lowered:
        parts = set(re.split(r"[._-]", low))
        score = sum(1 for token in tokens if token in low or token in parts)
        if score > best_score:
            best, best_score = pkg, score
    return (best, "") if best_score else (None, "")

def launch_package(pkg):
    # Android TV usa LEANBACK_LAUNCHER; Fire TV costuma usar LAUNCHER.
    categories = ("android.intent.category.LAUNCHER",
                  "android.intent.category.LEANBACK_LAUNCHER")
    out = ""
    for category in categories:
        ok, out = run_adb(["shell", "monkey", "-p", pkg, "-c", category, "1"], timeout=12)
        if ok and "no activities found" not in out.lower():
            return True, out
        ok2, activity = run_adb(["shell", "cmd", "package", "resolve-activity", "--brief",
                                 "-c", category, pkg], timeout=8)
        if ok2 and activity.strip() and "no activity found" not in activity.lower():
            ok3, out3 = run_adb(["shell", "am", "start", "-n", activity.splitlines()[0].strip()], timeout=12)
            if ok3:
                return True, out3
    return False, out

def open_url(url):
    ok, out = run_adb(["shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", url])
    if ok:
        return True, out
    # Fallback: abre o app da Pluto TV que estiver instalado na TV.
    pkg, err = resolve_package("pluto")
    if pkg:
        ok_app, out_app = launch_package(pkg)
        return ok_app, out_app or out
    return False, out

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send_json(self, code, data):
        raw = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/config":
            self.send_json(200, {"ip": DEFAULT_IP})
            return
        if path == "/api/status":
            ok, out = run_adb(["get-state"])
            self.send_json(200, {"connected": ok and "device" in out, "device": DEVICE, "message": out or ("Conectado" if ok else "Desconectado")})
            return
        if path == "/" or path == "/index.html":
            self.serve_file("static/index.html", "text/html; charset=utf-8")
            return
        if path == "/fundo-zdp.png":
            self.serve_file("static/fundo-zdp.png", "image/png")
            return
        self.send_error(404)

    def serve_file(self, rel, content_type):
        path = os.path.join(os.path.dirname(__file__), rel)
        try:
            data = open(path, "rb").read()
        except OSError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        global DEVICE
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            self.send_json(400, {"ok": False, "message": "Pedido inválido"})
            return

        if path == "/api/connect":
            ip = str(body.get("ip", "")).strip()
            if not re.fullmatch(r"(?:\d{1,3}\.){3}\d{1,3}", ip):
                self.send_json(400, {"ok": False, "message": "Digite um endereço IP válido, por exemplo 192.168.1.50"})
                return
            # Confere os octetos do endereço.
            if any(int(part) > 255 for part in ip.split(".")):
                self.send_json(400, {"ok": False, "message": "Endereço IP inválido"})
                return
            ok, out = connect_device(ip)
            if ok:
                self.send_json(200, {"ok": True, "message": "Fire TV encontrado. Se aparecer uma autorização na TV, escolha Permitir."})
            else:
                self.send_json(200, {"ok": False, "message": out or "Não conectou. Confira o IP e a Depuração ADB."})
            return

        if path == "/api/key":
            key = str(body.get("key", ""))
            keys = {
                "up": 19, "down": 20, "left": 21, "right": 22, "ok": 23,
                "back": 4, "home": 3, "menu": 82, "volup": 24, "voldown": 25,
                "mute": 164, "power": 26, "playpause": 85, "rewind":  rewind_code(),
                "fastforward":  fastforward_code()
            }
            if key not in keys:
                self.send_json(400, {"ok": False, "message": "Comando desconhecido"})
                return
            ok, out = send_key(keys[key])
            self.send_json(200, {"ok": ok, "message": out or ("Comando enviado" if ok else "Falha ao enviar comando")})
            return

        if path == "/api/app":
            name = str(body.get("app", "")).strip()
            if not name:
                self.send_json(400, {"ok": False, "message": "Informe o aplicativo"})
                return
            pkg, err = resolve_package(name)
            if err:
                self.send_json(200, {"ok": False, "message": err})
                return
            if not pkg:
                self.send_json(200, {"ok": False, "message": f"Não encontrei '{name}' instalado nesta TV"})
                return
            ok, out = launch_package(pkg)
            message = f"Abrindo {name.title()} ({pkg})" if ok else f"Não foi possível abrir {pkg}: {out}"
            self.send_json(200, {"ok": ok, "message": message})
            return

        if path == "/api/url":
            url = str(body.get("url", ""))
            if url != PLUTO_URL:
                self.send_json(400, {"ok": False, "message": "Link não permitido"})
                return
            ok, out = open_url(url)
            self.send_json(200, {"ok": ok, "message": out or ("Abrindo Pluto TV" if ok else "Não foi possível abrir a Pluto TV")})
            return

        if path == "/api/text":
            value = str(body.get("text", ""))[:120]
            # adb input text usa %s para espaços; restringimos caracteres de controle.
            value = re.sub(r"[\r\n\t]", " ", value)
            value = value.replace("%", r"\%").replace(" ", "%s")
            ok, out = run_adb(["shell", "input", "text", value])
            self.send_json(200, {"ok": ok, "message": out or ("Texto enviado" if ok else "Falha ao digitar")})
            return

        self.send_error(404)

def rewind_code():
    return 89

def fastforward_code():
    return 90

if __name__ == "__main__":
    print(f"Controle ZDP disponível em http://127.0.0.1:{PORT}")
    print(f"IP fixo do Fire TV: {DEFAULT_IP}")
    try:
        ok, out = connect_device(DEFAULT_IP)
        print("Fire TV conectado." if ok else f"Conectando ao Fire TV: {out or 'aguardando o aparelho'}")
    except subprocess.TimeoutExpired:
        print("Fire TV não respondeu; o app tentará novamente ao abrir a página.")
    print("Deixe esta janela do Termux aberta enquanto usa o controle.")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
