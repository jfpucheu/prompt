"""
Serveur HTTP léger pour diffuser le prompteur sur un appareil distant (iPad…).
Utilise Server-Sent Events (SSE). Stdlib uniquement ; zeroconf est optionnel
et annonce le nom promptinglive.local via mDNS.

Modèle de menace : le serveur écoute sur le réseau local (Wi-Fi de salle,
partage de connexion…). Il doit résister :
  - aux pages web malveillantes ouvertes sur le Mac ou l'iPad (CSRF vers /cmd,
    DNS rebinding pour lire /events) ;
  - aux requêtes malformées ou volumineuses qui pourraient planter ou geler
    l'application en plein concert.
Il n'authentifie pas les appareils du réseau local : quiconque y a accès peut
lire les paroles et piloter le prompteur, comme avec une télécommande.
"""
import ipaddress
import json
import os
import queue
import socket
import sys
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn
from urllib.parse import urlsplit

try:
    from zeroconf import ServiceInfo, Zeroconf as _Zeroconf
    _ZEROCONF_OK = True
except ImportError:
    _ZEROCONF_OK = False


DEFAULT_PORT = 8765
MDNS_HOST = "promptinglive.local"
# Ancien nom (avant le renommage en PromptingLive) : toujours annoncé pour que
# les iPad déjà configurés sur http://prompt-live.local:8765 continuent de marcher.
LEGACY_MDNS_HOST = "prompt-live.local"

MAX_BODY_BYTES = 4096        # une commande fait quelques dizaines d'octets
MAX_SSE_CLIENTS = 32         # chaque client SSE occupe un thread
MAX_PENDING_COMMANDS = 64    # au-delà, les plus anciennes sont abandonnées
MAX_BLOCK_INDEX = 1_000_000
REQUEST_TIMEOUT_S = 15       # aussi le délai max d'écriture vers un client SSE bloqué
KEEPALIVE_S = 15

_CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "connect-src 'self'; img-src 'self' data:; media-src 'self' blob: mediastream:; "
        "manifest-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")

_MANIFEST = json.dumps({
    "name": "PromptingLive",
    "short_name": "PromptingLive",
    "display": "fullscreen",
    "background_color": "#000000",
    "theme_color": "#000000",
    "start_url": "/",
    "icons": [{"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml"}],
}).encode()


def _asset_dir() -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "web")


def _load_assets() -> dict:
    """Fichiers du client web servis tels quels : {chemin URL: (type MIME, octets)}."""
    files = {
        "/": ("index.html", "text/html; charset=utf-8"),
        "/app.css": ("app.css", "text/css; charset=utf-8"),
        "/app.js": ("app.js", "text/javascript; charset=utf-8"),
        "/icon.svg": ("icon.svg", "image/svg+xml"),
    }
    assets = {}
    for url, (name, mime) in files.items():
        with open(os.path.join(_asset_dir(), name), "rb") as f:
            assets[url] = (mime, f.read())
    assets["/index.html"] = assets["/"]
    assets["/manifest.json"] = ("application/manifest+json", _MANIFEST)
    return assets


def _local_ip() -> str:
    """IP de l'interface qui sort vers Internet (aucun paquet n'est envoyé)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.settimeout(0)
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        finally:
            s.close()
    except OSError:
        return "127.0.0.1"


def _local_names() -> set:
    names = {"localhost", MDNS_HOST, LEGACY_MDNS_HOST}
    host = socket.gethostname().lower().rstrip(".")
    if host:
        short = host[:-6] if host.endswith(".local") else host
        names.update({short, short + ".local"})
    return names


def host_is_allowed(host_header: "str | None", local_names: set) -> bool:
    """Protection contre le DNS rebinding.

    Une page malveillante peut faire pointer son propre nom de domaine vers ce
    serveur : le navigateur envoie alors ce nom dans l'en-tête Host. On accepte
    uniquement une adresse IP littérale ou un nom local connu.
    """
    if not host_header:
        return True  # HTTP/1.0 sans Host : pas un navigateur, donc pas de rebinding
    host = host_header.strip().lower()
    if host.startswith("["):                      # IPv6 littérale : [::1]:8765
        return "]" in host
    hostname = host.rsplit(":", 1)[0] if host.count(":") == 1 else host
    hostname = hostname.rstrip(".")
    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        return hostname in local_names


def same_origin(origin: "str | None", host_header: "str | None") -> bool:
    """True si l'en-tête Origin désigne exactement ce serveur (schéma http + Host)."""
    if not origin or not host_header:
        return False
    parts = urlsplit(origin)
    return parts.scheme == "http" and parts.netloc.lower() == host_header.strip().lower()


def validate_command(data) -> "dict | None":
    """Normalise une commande reçue de l'iPad ; None si elle est invalide.

    Le thread Qt exécute ensuite la commande telle quelle : un champ d'un type
    inattendu y lèverait une exception qui arrêterait l'application.
    """
    if not isinstance(data, dict):
        return None
    cmd = data.get("cmd")
    if cmd in ("next", "prev", "autoscroll"):
        return {"cmd": cmd}
    if cmd == "scroll":
        d = data.get("d")
        return {"cmd": "scroll", "d": d} if d in ("up", "down") else None
    if cmd in ("goto", "scroll_block"):
        idx = data.get("index")
        if isinstance(idx, bool) or not isinstance(idx, int) or not 0 <= idx <= MAX_BLOCK_INDEX:
            return None
        return {"cmd": cmd, "index": idx}
    return None


class _ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    # Sous Windows, SO_REUSEADDR permet à un autre programme de détourner le port.
    allow_reuse_address = sys.platform != "win32"

    def handle_error(self, request, client_address):
        # Un iPad qui se met en veille coupe ses connexions : ce n'est pas une erreur.
        if isinstance(sys.exc_info()[1], OSError):
            return
        super().handle_error(request, client_address)


class PromptWebServer:
    """Diffuse le prompteur en temps réel via HTTP + Server-Sent Events."""

    def __init__(self, port: int = DEFAULT_PORT):
        self._port = port
        self._clients: list = []
        self._lock = threading.Lock()
        self._server: "HTTPServer | None" = None
        self._last_html: str = ""           # contenu quand le prompteur est actif
        self._last_setlist: list = []       # titres quand le prompteur est arrêté
        self._titles: list = []             # titres courants (pour l'overlay iPad)
        self._current_index: int = -1
        self._autoscroll: bool = False
        self._commands: deque = deque(maxlen=MAX_PENDING_COMMANDS)
        self._zeroconf = None
        self._mdns_infos: list = []
        self._assets = _load_assets()
        self._local_names = _local_names()

    # ── API publique ─────────────────────────────────────────────────────────

    def start(self) -> str:
        """Démarre le serveur ; retourne l'URL locale (ex. http://192.168.1.5:8765)."""
        self._server = _ThreadingHTTPServer(("", self._port), self._make_handler())
        threading.Thread(target=self._server.serve_forever, daemon=True,
                         name="promptinglive-http").start()
        self._start_mdns()
        return f"http://{_local_ip()}:{self._port}"

    def mdns_url(self) -> "str | None":
        """Retourne l'URL mDNS si l'annonce .local est active, sinon None."""
        if self._zeroconf and self._mdns_infos:
            return f"http://{MDNS_HOST}:{self._port}"
        return None

    def stop(self):
        self._stop_mdns()
        if self._server:
            with self._lock:
                for q in self._clients:
                    self._put(q, None)  # débloque les threads SSE
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    def push_song(self, html: str):
        """Envoie le contenu d'une nouvelle chanson à tous les clients."""
        with self._lock:
            self._last_html = html
        self._broadcast({"type": "song", "html": html})

    def push_setlist(self, titles: "list[str]"):
        """Affiche la liste des chansons (état repos, prompteur arrêté)."""
        titles = list(titles)
        with self._lock:
            self._last_html = ""
            self._last_setlist = titles
            self._current_index = -1
            self._autoscroll = False
        self._broadcast({"type": "setlist", "songs": titles})

    def push_scroll_line(self, index: int):
        """Envoie l'index du paragraphe visible en haut du viewport."""
        self._broadcast({"type": "scroll_line", "index": int(index)})

    def push_autoscroll(self, active: bool):
        """Synchronise l'état auto-scroll sur les clients web."""
        with self._lock:
            self._autoscroll = bool(active)
        self._broadcast({"type": "autoscroll", "active": bool(active)})

    def set_titles(self, titles: "list[str]"):
        """Mémorise la liste des titres pour l'overlay iPad."""
        with self._lock:
            self._titles = list(titles)

    def push_navigate(self, index: int):
        """Synchronise l'index de la chanson courante sur les clients web."""
        with self._lock:
            self._current_index = int(index)
            titles = self._titles
        self._broadcast({"type": "navigate", "index": int(index), "titles": titles})

    def poll_commands(self) -> list:
        """Retourne et vide la file des commandes (déjà validées) reçues de l'iPad."""
        with self._lock:
            cmds = list(self._commands)
            self._commands.clear()
        return cmds

    # ── mDNS ─────────────────────────────────────────────────────────────────

    def _start_mdns(self):
        if not _ZEROCONF_OK:
            return
        try:
            self._zeroconf = _Zeroconf()
        except Exception as e:
            print(f"[PromptingLive] mDNS indisponible : {e}", file=sys.stderr)
            self._zeroconf = None
            return
        address = socket.inet_aton(_local_ip())
        for instance, host in (("PromptingLive", MDNS_HOST), ("Prompt-Live", LEGACY_MDNS_HOST)):
            info = ServiceInfo(
                "_http._tcp.local.",
                f"{instance}._http._tcp.local.",
                addresses=[address],
                port=self._port,
                properties={"path": "/"},
                server=host + ".",
            )
            try:
                self._zeroconf.register_service(info)
                self._mdns_infos.append(info)
            except Exception as e:
                print(f"[PromptingLive] mDNS {host} indisponible : {e}", file=sys.stderr)
        if not self._mdns_infos:
            self._stop_mdns()

    def _stop_mdns(self):
        if self._zeroconf:
            try:
                for info in self._mdns_infos:
                    self._zeroconf.unregister_service(info)
                self._zeroconf.close()
            except Exception:
                pass
        self._zeroconf = None
        self._mdns_infos = []

    # ── Interne ──────────────────────────────────────────────────────────────

    @staticmethod
    def _put(q: queue.Queue, msg):
        """Dépose un message ; si le client est en retard, on jette son arriéré
        (seul le dernier état compte) au lieu de le déconnecter."""
        try:
            q.put_nowait(msg)
        except queue.Full:
            try:
                while True:
                    q.get_nowait()
            except queue.Empty:
                pass
            try:
                q.put_nowait(msg)
            except queue.Full:
                pass

    def _broadcast(self, payload: dict):
        msg = f"data: {json.dumps(payload)}\n\n".encode()
        with self._lock:
            for q in self._clients:
                self._put(q, msg)

    def _initial_state(self) -> "list[dict]":
        """Messages à envoyer à un nouveau client selon l'état courant (verrou tenu)."""
        msgs = []
        if self._last_html:
            msgs.append({"type": "song", "html": self._last_html})
            if self._current_index >= 0:
                msgs.append({"type": "navigate", "index": self._current_index,
                             "titles": self._titles})
            msgs.append({"type": "autoscroll", "active": self._autoscroll})
        elif self._last_setlist:
            msgs.append({"type": "setlist", "songs": self._last_setlist})
        return msgs

    def _make_handler(self):
        srv = self

        class _H(BaseHTTPRequestHandler):
            server_version = "PromptingLive"
            sys_version = ""
            timeout = REQUEST_TIMEOUT_S

            # ── Réponses ──────────────────────────────────────────────────────

            def _common_headers(self):
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Cache-Control", "no-store")

            def _send(self, status: int, body: bytes = b"", mime: str = "text/plain; charset=utf-8",
                      csp: bool = False):
                self.send_response(status)
                self._common_headers()
                if csp:
                    self.send_header("Content-Security-Policy", _CSP)
                if body:
                    self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if body:
                    self.wfile.write(body)

            def _host_ok(self) -> bool:
                if host_is_allowed(self.headers.get("Host"), srv._local_names):
                    return True
                self._send(421, b"Misdirected Request")
                return False

            # ── Méthodes ──────────────────────────────────────────────────────

            def do_GET(self):
                if not self._host_ok():
                    return
                path = urlsplit(self.path).path
                if path in srv._assets:
                    mime, body = srv._assets[path]
                    self._send(200, body, mime, csp=mime.startswith("text/html"))
                elif path == "/setlist":
                    with srv._lock:
                        data = {"titles": srv._titles, "current": srv._current_index}
                    self._send(200, json.dumps(data).encode(), "application/json")
                elif path == "/events":
                    self._sse()
                else:
                    self._send(404, b"Not Found")

            def do_POST(self):
                if not self._host_ok():
                    return
                if urlsplit(self.path).path != "/cmd":
                    self._send(404, b"Not Found")
                    return
                if not self._cmd_request_ok():
                    self._send(403, b"Forbidden")
                    return
                try:
                    n = int(self.headers.get("Content-Length", ""))
                except ValueError:
                    self._send(411, b"Length Required")
                    return
                if not 0 < n <= MAX_BODY_BYTES:
                    self._send(413, b"Payload Too Large")
                    return
                try:
                    cmd = validate_command(json.loads(self.rfile.read(n)))
                except Exception:  # JSON invalide, UTF-8 invalide, imbrication excessive…
                    cmd = None
                if cmd is None:
                    self._send(400, b"Bad Request")
                    return
                with srv._lock:
                    srv._commands.append(cmd)
                self._send(204)

            def _cmd_request_ok(self) -> bool:
                """Anti-CSRF : JSON obligatoire et requête de même origine.

                Un formulaire ou un fetch « simple » d'un autre site ne peut pas
                envoyer Content-Type: application/json sans requête préalable
                OPTIONS, que ce serveur refuse. L'en-tête Origin, quand il est
                présent, doit en plus désigner ce serveur.
                """
                ctype = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
                if ctype != "application/json":
                    return False
                origin = self.headers.get("Origin")
                if origin is not None:
                    return same_origin(origin, self.headers.get("Host"))
                site = self.headers.get("Sec-Fetch-Site")
                return site in (None, "same-origin", "none")

            # ── Server-Sent Events ────────────────────────────────────────────

            def _sse(self):
                q: queue.Queue = queue.Queue(maxsize=50)
                # Enregistre le client ET récupère l'état initial sous le même
                # verrou, pour ne rater aucun message diffusé entre les deux.
                with srv._lock:
                    if len(srv._clients) >= MAX_SSE_CLIENTS:
                        full = True
                    else:
                        full = False
                        srv._clients.append(q)
                        init = srv._initial_state()
                if full:
                    self._send(503, b"Too many clients")
                    return
                try:
                    self.send_response(200)
                    self._common_headers()
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Connection", "keep-alive")
                    self.end_headers()
                    self.wfile.write(b"retry: 2000\n\n")
                    for payload in init:
                        self.wfile.write(f"data: {json.dumps(payload)}\n\n".encode())
                    self.wfile.flush()
                    while True:
                        try:
                            msg = q.get(timeout=KEEPALIVE_S)
                        except queue.Empty:
                            msg = b": ping\n\n"  # évite que Safari / le routeur coupe
                        if msg is None:  # arrêt du serveur
                            break
                        self.wfile.write(msg)
                        self.wfile.flush()
                except OSError:  # client parti, ou bloqué au-delà du timeout
                    pass
                finally:
                    with srv._lock:
                        if q in srv._clients:
                            srv._clients.remove(q)

            def log_message(self, *_):
                pass  # pas de journal HTTP dans le terminal

        return _H
