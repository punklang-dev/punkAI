#!/usr/bin/env python3
"""
punkAI Studio 3.0 — Native Desktop Agentic IDE (Claude / Antigravity style)
- 100% pure `punk` 50 KB static 0-libc GGUF inference daemon (`punkai2 --studio`)
- 100% pure `punk` 0-libc Studio UI generator (`studio_gen.pnk` -> `studio/*`)
- Native GTK3 + Dual WebKit2 4.1 Desktop Window:
    Left/Center: Agentic Chat, Projects, File Explorer, Code Editor, Terminal
    Right      : Real Live Embedded WebKit2 Browser controlled by both User & AI
- Live Internet Search (Wikipedia + DuckDuckGo), Web Fetch, File R/W, Shell Exec
"""

import html as html_lib
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AI_DIR = os.path.dirname(os.path.abspath(__file__))
STUDIO_DIR = os.path.join(AI_DIR, "studio")
MODELS_DIR = os.path.join(AI_DIR, "models")
PUNKAI_BIN = os.path.join(AI_DIR, "punkai2")
DEFAULT_PROJECT = os.path.dirname(AI_DIR)  # /home/jsaenz/proyectos/smpl

DEFAULT_SYSTEM_PROMPT = (
    "Eres punkAI 3.0, asistente local directo, honesto y sin sermones corporativos en motor punk 0-libc. "
    "Responde claro en el idioma del usuario. Si recibes [DATOS DE INTERNET] o [RESULTADO], úsalos fielmente sin inventar.\n"
    "Herramientas (emite la etiqueta solo si la necesitas): "
    "[[WEB_SEARCH: consulta]] | [[BROWSE: https://url]] | [[LIST_FILES]] | [[READ_FILE: ruta]] | "
    "[[WRITE_FILE: ruta]]\\ncontenido\\n[[/WRITE_FILE]] | [[RUN_CMD: comando]]"
)

# ============================================================================
# 1. Persistent Warm `punkai2 --studio` Engine Wrapper (0-libc pure punk!)
# ============================================================================
class PunkAIEngine:
    def __init__(self):
        self.lock = threading.Lock()
        self.proc = None
        self.model_file = None
        self.threads = 6
        self.temp = 45
        self.system_prompt = DEFAULT_SYSTEM_PROMPT
        self.stats = {
            "ready": False, "load_ms": 0, "layers": 0, "dim": 0,
            "hidden": 0, "vocab": 0, "threads": 6, "ctx_len": 2048,
            "rss_mb": 0.0, "last_tps": 0.0, "pos": 0, "error": "",
        }
        self._stop_flag = False

    def _read_rss_mb(self):
        if not self.proc or self.proc.poll() is not None:
            return 0.0
        try:
            with open(f"/proc/{self.proc.pid}/status") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        return int(line.split()[1]) / 1024.0
        except Exception:
            pass
        return self.stats.get("rss_mb", 0.0)

    def _escape_line(self, s: str) -> str:
        return s.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\x1f")

    def start(self, model_filename=None, threads=None, system_prompt=None):
        with self.lock:
            if threads is not None:
                self.threads = max(1, min(12, int(threads)))
            if system_prompt is not None:
                self.system_prompt = system_prompt
            if model_filename is not None:
                self.model_file = model_filename
            if not self.model_file:
                models = list_models()
                if not models:
                    self.stats["ready"] = False
                    self.stats["error"] = "No hay modelos .gguf en ai/models/"
                    return dict(self.stats)
                self.model_file = models[0]["filename"]

            self._kill_locked()
            mpath = os.path.join(MODELS_DIR, self.model_file)
            if not os.path.isfile(mpath):
                self.stats["ready"] = False
                self.stats["error"] = f"Modelo no encontrado: {self.model_file}"
                return dict(self.stats)

            self.proc = subprocess.Popen(
                [PUNKAI_BIN, mpath, "--studio", "512", str(self.threads), str(self.temp)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                bufsize=0,
            )
            line = self._readline_locked()
            if not line.startswith("READY "):
                self.stats["ready"] = False
                self.stats["error"] = f"Error arrancando punkai2: {line}"
                return dict(self.stats)

            parts = line.split()
            self.stats.update({
                "ready": True,
                "load_ms": int(parts[1]),
                "layers": int(parts[2]),
                "dim": int(parts[3]),
                "hidden": int(parts[4]),
                "vocab": int(parts[5]),
                "threads": int(parts[6]),
                "ctx_len": int(parts[7]) if len(parts) > 7 else 2048,
                "pos": 0,
                "error": "",
            })
            self._send_sys_locked(self.system_prompt)
            self.stats["rss_mb"] = round(self._read_rss_mb(), 1)
            return dict(self.stats)

    def _kill_locked(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.write(b"QUIT\n")
                self.proc.stdin.flush()
                self.proc.wait(timeout=1.0)
            except Exception:
                try:
                    self.proc.kill()
                    self.proc.wait(timeout=1.0)
                except Exception:
                    pass
        self.proc = None

    def _readline_locked(self) -> str:
        buf = bytearray()
        while True:
            b = self.proc.stdout.read(1)
            if not b:
                break
            if b == b"\n":
                break
            buf.extend(b)
        return buf.decode("utf-8", "replace")

    def _send_sys_locked(self, sys_text: str):
        if not self.proc or self.proc.poll() is not None:
            return
        cmd = ("SYS " + self._escape_line(sys_text) + "\n").encode("utf-8")
        self.proc.stdin.write(cmd)
        self.proc.stdin.flush()
        self._readline_locked()
        self.stats["pos"] = 0

    def reset(self):
        with self.lock:
            if not self.proc or self.proc.poll() is not None:
                return
            self.proc.stdin.write(b"RESET\n")
            self.proc.stdin.flush()
            self._readline_locked()
            self.stats["pos"] = 0

    def set_system_prompt(self, sp: str):
        with self.lock:
            self.system_prompt = sp
            if self.proc and self.proc.poll() is None:
                self._send_sys_locked(sp)
            return dict(self.stats)

    def request_stop(self):
        self._stop_flag = True
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.kill()
            except Exception:
                pass

    def stream_turn(self, message: str, max_tokens: int = 512, temp: int = 45):
        """Generator yielding ('token', str) and finally ('stats', dict)."""
        self._stop_flag = False
        with self.lock:
            if not self.proc or self.proc.poll() is not None:
                # Auto-restart warm daemon (~30 ms!)
                pass
        if not self.proc or self.proc.poll() is not None:
            self.start()

        with self.lock:
            # Keep KV-cache comfortably below ctx_len
            if self.stats.get("pos", 0) > self.stats.get("ctx_len", 2048) - 420:
                self.proc.stdin.write(b"RESET\n")
                self.proc.stdin.flush()
                self._readline_locked()
                self.stats["pos"] = 0

            msg_clean = self._escape_line(message[:16000])
            cmd = f"TURN {max_tokens} {temp} {msg_clean}\n".encode("utf-8")
            self.proc.stdin.write(cmd)
            self.proc.stdin.flush()

            pending = bytearray()
            while True:
                if self._stop_flag:
                    break
                b = self.proc.stdout.read(1)
                if not b:
                    break
                if b[0] == 0x1E:  # Record separator -> STATS line follows!
                    if pending:
                        yield ("token", pending.decode("utf-8", "replace"))
                        pending.clear()
                    sline = self._readline_locked()
                    if sline.startswith("STATS "):
                        sp = sline.split()
                        pf_tok, pf_ms, gen, gen_ms, tps_x10, pos = [int(x) for x in sp[1:7]]
                        self.stats["last_tps"] = tps_x10 / 10.0
                        self.stats["pos"] = pos
                        self.stats["rss_mb"] = round(self._read_rss_mb(), 1)
                        yield ("stats", {
                            "tps": self.stats["last_tps"],
                            "gen": gen,
                            "prefill_toks": pf_tok,
                            "prefill_ms": pf_ms,
                            "gen_ms": gen_ms,
                            "pos": pos,
                            "ctx_len": self.stats["ctx_len"],
                            "rss_mb": self.stats["rss_mb"],
                            "layers": self.stats["layers"],
                            "dim": self.stats["dim"],
                            "load_ms": self.stats["load_ms"],
                        })
                    break
                pending.extend(b)
                # Flush as soon as pending forms valid UTF-8
                try:
                    txt = pending.decode("utf-8")
                    pending.clear()
                    yield ("token", txt)
                except UnicodeDecodeError:
                    if len(pending) >= 4:
                        yield ("token", pending.decode("utf-8", "replace"))
                        pending.clear()

        if self._stop_flag:
            # Relaunch warm daemon cleanly for next turn (~30 ms)
            self.start()

    def shutdown(self):
        with self.lock:
            self._kill_locked()


# ============================================================================
# 2. Local Models, Projects, Files, Terminal & Live Internet Tools
# ============================================================================
MODEL_PRIORITY = [
    ("Dolphin3.0-Llama3.2-3B-Q4_K_M.gguf", "Dolphin 3.0 3B · Libre / Tool-Use"),
    ("qwen2.5-3b-instruct-q4_k_m.gguf",    "Qwen2.5 3B · Código & Lógica"),
    ("Llama-3.2-3B-Instruct-Q4_K_M.gguf",  "Llama 3.2 3B · Español Fluido"),
    ("qwen2.5-0.5b-instruct-q4_0.gguf",    "Qwen2.5 0.5B · Turbo 78 tok/s"),
]

def list_models():
    os.makedirs(MODELS_DIR, exist_ok=True)
    known = {fn: lbl for fn, lbl in MODEL_PRIORITY}
    order = {fn: idx for idx, (fn, _) in enumerate(MODEL_PRIORITY)}
    found = []
    for fn in os.listdir(MODELS_DIR):
        if not fn.endswith(".gguf"):
            continue
        fp = os.path.join(MODELS_DIR, fn)
        sz = os.path.getsize(fp)
        # Skip incomplete tiny partial downloads (< 50 MB)
        if sz < 50 * 1024 * 1024:
            continue
        found.append({
            "filename": fn,
            "label": known.get(fn, fn.replace(".gguf", "")),
            "size_mb": round(sz / (1024 * 1024)),
            "sort": order.get(fn, 99),
        })
    found.sort(key=lambda x: (x["sort"], x["filename"]))
    return found


def safe_rel_path(project_dir: str, rel: str) -> str:
    base = os.path.realpath(project_dir)
    target = os.path.realpath(os.path.join(base, rel.lstrip("/")))
    if target != base and not target.startswith(base + os.sep):
        raise ValueError("Ruta fuera del proyecto activo")
    return target


def list_project_files(project_dir: str, max_entries: int = 180):
    skip_dirs = {".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "models"}
    entries = []
    base = os.path.realpath(project_dir)
    def walk(cur, depth):
        if len(entries) >= max_entries or depth > 3:
            return
        try:
            items = sorted(os.listdir(cur), key=lambda n: (not os.path.isdir(os.path.join(cur, n)), n.lower()))
        except Exception:
            return
        for name in items:
            if len(entries) >= max_entries:
                return
            if name.startswith(".") and name not in (".gitignore",):
                continue
            full = os.path.join(cur, name)
            is_dir = os.path.isdir(full)
            if is_dir and name in skip_dirs:
                continue
            rel = os.path.relpath(full, base)
            entries.append({"name": name, "path": rel, "is_dir": is_dir, "depth": depth})
            if is_dir and depth < 2:
                walk(full, depth + 1)
    walk(base, 0)
    return entries


def run_shell_cmd(project_dir: str, cmd: str, timeout: int = 25):
    try:
        p = subprocess.run(
            cmd, shell=True, cwd=project_dir,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, timeout=timeout,
        )
        out = p.stdout or ""
        if len(out) > 6000:
            out = out[:6000] + "\n... [salida truncada]"
        return {"exit_code": p.returncode, "output": out, "cwd": project_dir}
    except subprocess.TimeoutExpired:
        return {"exit_code": 124, "output": f"Tiempo agotado ({timeout}s).", "cwd": project_dir}
    except Exception as e:
        return {"exit_code": 1, "output": str(e), "cwd": project_dir}


def _http_get(url: str, timeout: int = 8) -> bytes:
    req = urllib.request.Request(url, headers={
        "User-Agent": "punkAI-Studio/3.0 (https://github.com/punklang-dev/punkAI; local-agent)",
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(300_000)


def _strip_html(raw_html: str) -> str:
    s = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|header)[^>]*>.*?</\1>", " ", raw_html)
    s = re.sub(r"(?is)<br\s*/?>|</(p|div|li|h[1-6]|tr)>", "\n", s)
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    s = html_lib.unescape(s)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in s.splitlines()]
    lines = [ln for ln in lines if len(ln) > 2]
    return "\n".join(lines)


STOP_WORDS = frozenset({
    "quiero", "que", "me", "digas", "dime", "explica", "explicame", "explícame", "busca", "buscar",
    "internet", "en", "de", "del", "la", "el", "los", "las", "un", "una", "unos", "unas", "por", "para",
    "con", "sin", "sobre", "cual", "cuál", "cuales", "cuáles", "son", "es", "está", "esta", "están",
    "como", "cómo", "tipo", "compuesta", "compuesto", "hecha", "hecho", "qué", "quien", "quién",
    "navegador", "abre", "abrir", "ficha", "pagina", "página", "web", "exactamente", "porfa", "favor",
})

def _clean_keywords(query: str) -> str:
    words = re.findall(r"[A-Za-zÀ-ÿ0-9._+-]+", query)
    kept = [w for w in words if w.lower() not in STOP_WORDS and len(w) > 1]
    return " ".join(kept[:7]) if kept else query.strip()[:80]


def _wiki_search(lang: str, q: str):
    q_enc = urllib.parse.quote(q)
    wurl = f"https://{lang}.wikipedia.org/w/api.php?action=query&list=search&srsearch={q_enc}&srlimit=2&format=json"
    wdata = json.loads(_http_get(wurl, timeout=6).decode("utf-8", "replace"))
    hits = wdata.get("query", {}).get("search", [])
    if not hits:
        return None
    title = hits[0]["title"]
    t_enc = urllib.parse.quote(title)
    eurl = f"https://{lang}.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1&exchars=1600&titles={t_enc}&format=json"
    edata = json.loads(_http_get(eurl, timeout=6).decode("utf-8", "replace"))
    for pg in edata.get("query", {}).get("pages", {}).values():
        ext = pg.get("extract", "").strip()
        if ext:
            wiki_url = f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
            return {"title": f"Wikipedia ({lang}): {title}", "url": wiki_url, "snippet": ext[:1400]}
    return None


def tool_web_search(query: str):
    """Live Internet search combining DuckDuckGo Lite + Wikipedia ES/EN (fast, 0 API keys!)."""
    results = []
    top_url = ""
    kw = _clean_keywords(query)
    # Also extract proper-noun candidate (e.g. "Monster Energy") for Wikipedia accuracy
    caps = re.findall(r"\b[A-ZÁÉÍÓÚÑ][A-Za-zÀ-ÿ0-9+-]+(?:\s+[A-ZÁÉÍÓÚÑ][A-Za-zÀ-ÿ0-9+-]+)*", query)
    wiki_q = caps[-1] if caps else kw

    # 1. Wikipedia ES (fallback to EN if ES has no hit)
    for lang, wq in (("es", wiki_q), ("es", kw), ("en", wiki_q)):
        try:
            w = _wiki_search(lang, wq)
            if w:
                top_url = w["url"]
                results.append(w)
                break
        except Exception:
            pass

    # 2. DuckDuckGo Lite live web search (returns clean HTML with 10 real web links + snippets!)
    try:
        durl = f"https://lite.duckduckgo.com/lite/?q={urllib.parse.quote(kw)}"
        raw = _http_get(durl, timeout=8).decode("utf-8", "replace")
        links = re.findall(r'<a[^>]*href=["\']([^"\']+)["\'][^>]*class=["\']result-link["\'][^>]*>(.*?)</a>', raw, re.S)
        if not links:
            links = re.findall(r'class=["\']result-link["\'][^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', raw, re.S)
        snips = re.findall(r'class=["\']result-snippet["\'][^>]*>(.*?)</td>', raw, re.S)
        for idx, (href, title_h) in enumerate(links[:5]):
            m_ud = re.search(r"uddg=([^&]+)", href)
            real_url = urllib.parse.unquote(m_ud.group(1)) if m_ud else href
            title_c = re.sub(r"<[^>]+>", "", html_lib.unescape(title_h)).strip()
            snip_c = re.sub(r"<[^>]+>", "", html_lib.unescape(snips[idx])).strip() if idx < len(snips) else ""
            if real_url.startswith("http"):
                if not top_url:
                    top_url = real_url
                results.append({"title": title_c, "url": real_url, "snippet": snip_c})
    except Exception:
        pass

    # 3. If no Wikipedia extract was found, fetch concise text from top DuckDuckGo URL!
    if results and not any("Wikipedia" in r["title"] for r in results) and top_url:
        fetched = tool_fetch_url(top_url)
        if fetched["ok"]:
            results[0]["snippet"] = (results[0]["snippet"] + "\n" + fetched["text"][:1000]).strip()

    if not results:
        return {"ok": False, "url": "", "text": "Sin resultados en internet para: " + query, "llm_text": "", "summary": "sin resultados"}

    formatted = []
    for r in results[:5]:
        formatted.append(f"- {r['title']} ({r['url']})\n  {r['snippet']}")
    full_txt = "\n\n".join(formatted)[:2600]

    # Build a laser-compact (~700 char / ~160 tok) high-signal excerpt for fast CPU prefill!
    q_terms = [w.lower() for w in kw.split() if len(w) > 2]
    all_lines = []
    for r in results[:4]:
        for seg in re.split(r"(?<=[.!?])\s+|\n+", r["snippet"]):
            seg = seg.strip()
            if len(seg) > 25:
                score = sum(1 for t in q_terms if t in seg.lower())
                if any(k in seg.lower() for k in ("ingredient", "contiene", "cafeín", "taurin", "azúcar", "vitamina", "agua", "compuest", "caffeine", "sugar")):
                    score += 3
                all_lines.append((score, seg))
    all_lines.sort(key=lambda x: -x[0])
    picked, total_c = [], 0
    for _, seg in all_lines:
        if seg in picked:
            continue
        if total_c + len(seg) > 450 and picked:
            break
        picked.append(seg)
        total_c += len(seg)
    llm_txt = f"Fuente: {top_url}\n" + " ".join(picked)
    return {"ok": True, "url": top_url, "text": full_txt, "llm_text": llm_txt[:500], "summary": f"{len(results)} fuentes"}


def tool_fetch_url(url: str):
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        raw = _http_get(url, timeout=8).decode("utf-8", "replace")
        tm = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw)
        title = html_lib.unescape(tm.group(1)).strip() if tm else url
        text = _strip_html(raw)[:2800]
        return {"ok": True, "url": url, "title": title, "text": f"Título: {title}\nURL: {url}\n\n{text}", "summary": title[:40]}
    except Exception as e:
        return {"ok": False, "url": url, "title": url, "text": f"Error leyendo {url}: {e}", "summary": "error"}


# ============================================================================
# 3. Studio Application State & Browser Bridge
# ============================================================================
class StudioApp:
    def __init__(self, project_dir: str):
        self.project_dir = os.path.realpath(project_dir)
        self.recent_projects = [self.project_dir]
        self.engine = PunkAIEngine()
        self.browser_url = "https://es.wikipedia.org/wiki/Portada"
        self.browser_nav_cb = None
        self.browser_toggle_cb = None
        self.browser_read_cb = None
        self.has_native_browser = False

    def navigate_browser(self, url: str):
        if not url:
            return
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        self.browser_url = url
        if self.browser_nav_cb:
            self.browser_nav_cb(url)

    def toggle_browser(self):
        if self.browser_toggle_cb:
            self.browser_toggle_cb()

    def read_browser_page(self):
        if self.browser_read_cb:
            res = self.browser_read_cb()
            if res and res.get("ok"):
                return res
        return tool_fetch_url(self.browser_url)


# ============================================================================
# 4. Smart Intent Detection & Multi-Step Agentic Tool Execution
# ============================================================================
WEB_HINT_RE = re.compile(
    r"(?i)(busca\w*\s+en\s+internet|buscar\s+|abre\s+.*navegador|wikipedia|noticias|hoy\s+en|"
    r"precio\s+de|tiempo\s+en|clima\s+en|última\s+versión|quién\s+ganó|"
    r"de\s+qué\s+está\s+compuest|ingredientes\s+de|monster\s+energy|red\s+bull)"
)
URL_RE = re.compile(r"https?://[^\s<>\"')]+")
LIST_HINT_RE = re.compile(r"(?i)(lista\s+los\s+archivos|qué\s+archivos\s+hay|explora\s+el\s+proyecto|estructura\s+del\s+proyecto)")

TOOL_PATTERNS = [
    ("web_search", re.compile(r"\[\[WEB_SEARCH:\s*(.+?)\]\]", re.S)),
    ("browse",     re.compile(r"\[\[BROWSE:\s*(.+?)\]\]", re.S)),
    ("list_files", re.compile(r"\[\[LIST_FILES\]\]")),
    ("read_file",  re.compile(r"\[\[READ_FILE:\s*(.+?)\]\]", re.S)),
    ("write_file", re.compile(r"\[\[WRITE_FILE:\s*(.+?)\]\]\s*\n?(.*?)\[\[/WRITE_FILE\]\]", re.S)),
    ("run_cmd",    re.compile(r"\[\[RUN_CMD:\s*(.+?)\]\]", re.S)),
]

def extract_search_query(msg: str) -> str:
    q = re.sub(r"(?i)^(busca\w*\s+en\s+internet|buscar|dime|explica\w*|quiero\s+que\s+me\s+digas)\s+", "", msg.strip())
    q = re.sub(r"(?i)\s+y\s+abre\s+.*$", "", q)
    q = q.strip(" ?¿¡!.,")
    return q[:120] if q else msg[:120]


def run_agent_stream(app: StudioApp, payload: dict, emit):
    msg = (payload.get("message") or "").strip()
    attachments = payload.get("attachments") or []
    tools = payload.get("tools") or {}
    use_web = bool(tools.get("web", True))
    use_browser = bool(tools.get("browser", True))
    use_files = bool(tools.get("files", True))
    use_term = bool(tools.get("terminal", True))
    temp = int(payload.get("temp", 45))
    max_tokens = int(payload.get("max_tokens", 512))

    tool_seq = 0
    def next_tid():
        nonlocal tool_seq
        tool_seq += 1
        return f"t{tool_seq}"

    context_blocks = []

    # 1. Include user attachments (files or captured browser page)
    for att in attachments:
        context_blocks.append(f"[ADJUNTO: {att.get('name', 'archivo')}]\n{att.get('content', '')[:3500]}")

    # 2. Explicit slash commands (/web, /open, /read, /run)
    if msg.startswith("/web ") and use_web:
        q = msg[5:].strip()
        tid = next_tid()
        emit({"type": "tool_start", "id": tid, "tool": "WEB_SEARCH", "label": f"Buscando: {q}"})
        res = tool_web_search(q)
        if res["ok"] and res["url"] and use_browser:
            app.navigate_browser(res["url"])
        emit({"type": "tool_done", "id": tid, "tool": "WEB_SEARCH", "summary": res["summary"], "url": res["url"], "output": res["text"]})
        context_blocks.append(f"[DATOS DE INTERNET para '{q}']\n{res.get('llm_text') or res['text'][:750]}")
        msg = f"Responde de forma clara usando los datos de internet obtenidos sobre: {q}"

    elif msg.startswith("/open "):
        url = msg[6:].strip()
        tid = next_tid()
        emit({"type": "tool_start", "id": tid, "tool": "BROWSE", "label": f"Navegando a {url}"})
        if use_browser:
            app.navigate_browser(url)
        res = tool_fetch_url(url)
        emit({"type": "tool_done", "id": tid, "tool": "BROWSE", "summary": res["summary"], "url": res["url"], "output": res["text"]})
        context_blocks.append(f"[CONTENIDO DE LA PÁGINA {res['url']}]\n{res['text']}")
        msg = f"Resume y analiza la página {res['url']}."

    elif msg.startswith("/read ") and use_files:
        rel = msg[6:].strip()
        tid = next_tid()
        emit({"type": "tool_start", "id": tid, "tool": "READ_FILE", "label": f"Leyendo {rel}"})
        try:
            fp = safe_rel_path(app.project_dir, rel)
            txt = open(fp, "r", encoding="utf-8", errors="replace").read(4500)
            emit({"type": "tool_done", "id": tid, "tool": "READ_FILE", "summary": f"{len(txt)} B", "output": txt[:1200]})
            context_blocks.append(f"[ARCHIVO {rel}]\n{txt}")
        except Exception as e:
            emit({"type": "tool_done", "id": tid, "tool": "READ_FILE", "summary": "error", "output": str(e)})
        msg = f"Analiza el archivo {rel}."

    elif msg.startswith("/run ") and use_term:
        cmd = msg[5:].strip()
        tid = next_tid()
        emit({"type": "tool_start", "id": tid, "tool": "RUN_CMD", "label": cmd})
        res = run_shell_cmd(app.project_dir, cmd)
        emit({"type": "tool_done", "id": tid, "tool": "RUN_CMD", "summary": f"exit {res['exit_code']}", "output": res["output"]})
        emit({"type": "terminal_out", "cmd": cmd, "output": res["output"], "exit_code": res["exit_code"]})
        context_blocks.append(f"[TERMINAL: $ {cmd} (exit {res['exit_code']})]\n{res['output'][:2000]}")
        msg = f"Explica el resultado de ejecutar `{cmd}`."

    else:
        # 3. Automatic live RAG pre-tools for obvious URLs / web queries / project listing
        m_url = URL_RE.search(msg)
        if m_url and (use_web or use_browser):
            url = m_url.group(0)
            tid = next_tid()
            emit({"type": "tool_start", "id": tid, "tool": "BROWSE", "label": f"Abriendo {url}"})
            if use_browser:
                app.navigate_browser(url)
            res = tool_fetch_url(url)
            emit({"type": "tool_done", "id": tid, "tool": "BROWSE", "summary": res["summary"], "url": res["url"], "output": res["text"]})
            context_blocks.append(f"[DATOS DE INTERNET - {res['url']}]\n{res['text']}")
        elif use_web and WEB_HINT_RE.search(msg):
            q = extract_search_query(msg)
            tid = next_tid()
            emit({"type": "tool_start", "id": tid, "tool": "WEB_SEARCH", "label": f"Buscando: {q}"})
            res = tool_web_search(q)
            if res["ok"] and res["url"] and use_browser:
                app.navigate_browser(res["url"])
            emit({"type": "tool_done", "id": tid, "tool": "WEB_SEARCH", "summary": res["summary"], "url": res["url"], "output": res["text"]})
            if res["ok"]:
                context_blocks.append(f"[DATOS DE INTERNET EN VIVO]\n{res.get('llm_text') or res['text'][:750]}")

        if use_files and LIST_HINT_RE.search(msg):
            tid = next_tid()
            emit({"type": "tool_start", "id": tid, "tool": "LIST_FILES", "label": app.project_dir})
            items = list_project_files(app.project_dir, max_entries=80)
            listing = "\n".join(("📁 " if it["is_dir"] else "📄 ") + it["path"] for it in items)
            emit({"type": "tool_done", "id": tid, "tool": "LIST_FILES", "summary": f"{len(items)} elementos", "output": listing})
            context_blocks.append(f"[ARCHIVOS DEL PROYECTO {app.project_dir}]\n{listing}")

    # 4. Run up to 3 ReAct agent steps on the warm `punkai2` daemon!
    cur_prompt = ("\n\n".join(context_blocks) + "\n\n" + msg) if context_blocks else msg

    for step in range(3):
        full_reply = []
        last_stats = None
        for kind, val in app.engine.stream_turn(cur_prompt, max_tokens=max_tokens, temp=temp):
            if kind == "token":
                full_reply.append(val)
                emit({"type": "token", "text": val})
            elif kind == "stats":
                last_stats = val
                emit({"type": "stats", **val})

        reply_text = "".join(full_reply)

        # Check if model emitted any explicit tool call [[...]]
        executed = []
        for tname, pat in TOOL_PATTERNS:
            for m in pat.finditer(reply_text):
                if tname == "web_search" and use_web:
                    q = m.group(1).strip()
                    tid = next_tid()
                    emit({"type": "tool_start", "id": tid, "tool": "WEB_SEARCH", "label": f"Buscando: {q}"})
                    res = tool_web_search(q)
                    if res["ok"] and res["url"] and use_browser:
                        app.navigate_browser(res["url"])
                    emit({"type": "tool_done", "id": tid, "tool": "WEB_SEARCH", "summary": res["summary"], "url": res["url"], "output": res["text"]})
                    executed.append(f"[RESULTADO WEB_SEARCH '{q}']\n{res['text']}")

                elif tname == "browse" and (use_browser or use_web):
                    url = m.group(1).strip()
                    tid = next_tid()
                    emit({"type": "tool_start", "id": tid, "tool": "BROWSE", "label": f"Abriendo {url}"})
                    if use_browser:
                        app.navigate_browser(url)
                    res = tool_fetch_url(url)
                    emit({"type": "tool_done", "id": tid, "tool": "BROWSE", "summary": res["summary"], "url": res["url"], "output": res["text"]})
                    executed.append(f"[RESULTADO BROWSE '{url}']\n{res['text']}")

                elif tname == "list_files" and use_files:
                    tid = next_tid()
                    emit({"type": "tool_start", "id": tid, "tool": "LIST_FILES", "label": app.project_dir})
                    items = list_project_files(app.project_dir, max_entries=80)
                    listing = "\n".join(("📁 " if it["is_dir"] else "📄 ") + it["path"] for it in items)
                    emit({"type": "tool_done", "id": tid, "tool": "LIST_FILES", "summary": f"{len(items)} elementos", "output": listing})
                    executed.append(f"[RESULTADO LIST_FILES]\n{listing}")

                elif tname == "read_file" and use_files:
                    rel = m.group(1).strip()
                    tid = next_tid()
                    emit({"type": "tool_start", "id": tid, "tool": "READ_FILE", "label": f"Leyendo {rel}"})
                    try:
                        fp = safe_rel_path(app.project_dir, rel)
                        txt = open(fp, "r", encoding="utf-8", errors="replace").read(4000)
                        emit({"type": "tool_done", "id": tid, "tool": "READ_FILE", "summary": f"{len(txt)} B", "output": txt[:1200]})
                        executed.append(f"[RESULTADO READ_FILE '{rel}']\n{txt}")
                    except Exception as e:
                        emit({"type": "tool_done", "id": tid, "tool": "READ_FILE", "summary": "error", "output": str(e)})
                        executed.append(f"[ERROR READ_FILE '{rel}']: {e}")

                elif tname == "write_file" and use_files:
                    rel = m.group(1).strip()
                    content = m.group(2)
                    tid = next_tid()
                    emit({"type": "tool_start", "id": tid, "tool": "WRITE_FILE", "label": f"Escribiendo {rel}"})
                    try:
                        fp = safe_rel_path(app.project_dir, rel)
                        os.makedirs(os.path.dirname(fp), exist_ok=True)
                        with open(fp, "w", encoding="utf-8") as f:
                            f.write(content)
                        emit({"type": "tool_done", "id": tid, "tool": "WRITE_FILE", "summary": f"{len(content)} B guardados", "path": rel, "output": content[:800]})
                        emit({"type": "file_changed", "path": rel})
                        executed.append(f"[RESULTADO WRITE_FILE '{rel}']: archivo guardado ({len(content)} bytes).")
                    except Exception as e:
                        emit({"type": "tool_done", "id": tid, "tool": "WRITE_FILE", "summary": "error", "output": str(e)})
                        executed.append(f"[ERROR WRITE_FILE '{rel}']: {e}")

                elif tname == "run_cmd" and use_term:
                    cmd = m.group(1).strip()
                    tid = next_tid()
                    emit({"type": "tool_start", "id": tid, "tool": "RUN_CMD", "label": cmd})
                    res = run_shell_cmd(app.project_dir, cmd)
                    emit({"type": "tool_done", "id": tid, "tool": "RUN_CMD", "summary": f"exit {res['exit_code']}", "output": res["output"]})
                    emit({"type": "terminal_out", "cmd": cmd, "output": res["output"], "exit_code": res["exit_code"]})
                    executed.append(f"[RESULTADO RUN_CMD '{cmd}' (exit {res['exit_code']})]\n{res['output'][:2000]}")

        if not executed:
            break
        # Strip raw [[...]] tags cleanly from displayed text before streaming next step
        cleaned = reply_text
        for _, pat in TOOL_PATTERNS:
            cleaned = pat.sub("", cleaned)
        emit({"type": "replace_text", "text": cleaned.strip() + ("\n\n" if cleaned.strip() else "")})
        cur_prompt = "\n\n".join(executed) + "\n\nContinúa y responde claramente al usuario con estos resultados."

    emit({"type": "done"})


# ============================================================================
# 5. Local Loopback HTTP/SSE Server (Serves Pure-punk Generated Studio UI)
# ============================================================================
def make_handler(app: StudioApp):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def _send_json(self, obj, code=200):
            data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json(self):
            ln = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(ln) if ln > 0 else b"{}"
            return json.loads(raw.decode("utf-8", "replace"))

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            p = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if p in ("/", "/index.html", "/style.css", "/app.js"):
                fn = "index.html" if p == "/" else p.lstrip("/")
                fp = os.path.join(STUDIO_DIR, fn)
                ctype = {"index.html": "text/html; charset=utf-8", "style.css": "text/css; charset=utf-8", "app.js": "application/javascript; charset=utf-8"}[fn]
                data = open(fp, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return

            if p == "/api/state":
                return self._send_json({
                    "models": list_models(),
                    "active_model": app.engine.model_file,
                    "engine": app.engine.stats,
                    "project_dir": app.project_dir,
                    "recent_projects": app.recent_projects,
                    "threads": app.engine.threads,
                    "temp": app.engine.temp,
                    "system_prompt": app.engine.system_prompt,
                    "default_system_prompt": DEFAULT_SYSTEM_PROMPT,
                    "browser_url": app.browser_url,
                    "has_native_browser": app.has_native_browser,
                })

            if p == "/api/files":
                return self._send_json({"entries": list_project_files(app.project_dir)})

            if p == "/api/file":
                rel = qs.get("path", [""])[0]
                try:
                    fp = safe_rel_path(app.project_dir, rel)
                    content = open(fp, "r", encoding="utf-8", errors="replace").read(200_000)
                    return self._send_json({"ok": True, "path": rel, "content": content})
                except Exception as e:
                    return self._send_json({"ok": False, "error": str(e)}, 400)

            if p == "/api/browser/page":
                return self._send_json(app.read_browser_page())

            self.send_response(404)
            self.end_headers()

        def do_POST(self):
            p = urllib.parse.urlparse(self.path).path
            body = self._read_json()

            if p == "/api/model":
                if "system_prompt" in body and "model" not in body and "threads" not in body:
                    st = app.engine.set_system_prompt(body["system_prompt"])
                else:
                    st = app.engine.start(
                        model_filename=body.get("model"),
                        threads=body.get("threads"),
                        system_prompt=body.get("system_prompt"),
                    )
                return self._send_json({"ok": st.get("ready", False), "engine": st})

            if p == "/api/reset":
                app.engine.reset()
                return self._send_json({"ok": True})

            if p == "/api/stop":
                app.engine.request_stop()
                return self._send_json({"ok": True})

            if p == "/api/project":
                target = os.path.expanduser((body.get("path") or "").strip())
                if not target:
                    return self._send_json({"ok": False, "error": "Ruta vacía"}, 400)
                if body.get("create") and not os.path.exists(target):
                    try:
                        os.makedirs(target, exist_ok=True)
                    except Exception as e:
                        return self._send_json({"ok": False, "error": str(e)}, 400)
                if not os.path.isdir(target):
                    return self._send_json({"ok": False, "error": "La carpeta no existe"}, 400)
                app.project_dir = os.path.realpath(target)
                if app.project_dir not in app.recent_projects:
                    app.recent_projects.insert(0, app.project_dir)
                    app.recent_projects = app.recent_projects[:6]
                return self._send_json({"ok": True, "project_dir": app.project_dir})

            if p == "/api/file":
                rel = (body.get("path") or "").strip()
                content = body.get("content", "")
                try:
                    fp = safe_rel_path(app.project_dir, rel)
                    os.makedirs(os.path.dirname(fp), exist_ok=True)
                    with open(fp, "w", encoding="utf-8") as f:
                        f.write(content)
                    return self._send_json({"ok": True, "path": rel})
                except Exception as e:
                    return self._send_json({"ok": False, "error": str(e)}, 400)

            if p == "/api/terminal":
                cmd = (body.get("cmd") or "").strip()
                return self._send_json(run_shell_cmd(app.project_dir, cmd))

            if p == "/api/browser/navigate":
                app.navigate_browser(body.get("url", ""))
                return self._send_json({"ok": True, "url": app.browser_url})

            if p == "/api/browser/toggle":
                app.toggle_browser()
                return self._send_json({"ok": True})

            if p == "/api/chat":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()

                def emit(ev):
                    try:
                        chunk = ("data: " + json.dumps(ev, ensure_ascii=False) + "\n\n").encode("utf-8")
                        self.wfile.write(chunk)
                        self.wfile.flush()
                    except Exception:
                        pass

                try:
                    run_agent_stream(app, body, emit)
                except Exception as e:
                    emit({"type": "error", "message": str(e)})
                    emit({"type": "done"})
                return

            self.send_response(404)
            self.end_headers()

    return Handler


def find_free_port(preferred=7860):
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    return 7860


# ============================================================================
# 6. Native GTK3 + Dual WebKit2 4.1 Desktop Window (Claude/Antigravity + Live Browser!)
# ============================================================================
def run_gtk_desktop(app: StudioApp, port: int):
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("WebKit2", "4.1")
    from gi.repository import Gdk, GLib, Gtk, WebKit2

    app.has_native_browser = True

    settings_gtk = Gtk.Settings.get_default()
    if settings_gtk:
        settings_gtk.set_property("gtk-application-prefer-dark-theme", True)

    css_prov = Gtk.CssProvider()
    css_prov.load_from_data(b"""
        window, .browser-bar { background-color: #10131c; color: #e8edf7; }
        .browser-bar { border-bottom: 1px solid #262e42; padding: 6px 8px; }
        .browser-bar entry {
            background: #161b26; color: #e8edf7; border: 1px solid #2a344a;
            border-radius: 7px; padding: 4px 10px; font-size: 12.5px;
        }
        .browser-bar button {
            background: #161b26; color: #cbd5e1; border: 1px solid #2a344a;
            border-radius: 7px; padding: 4px 9px; font-size: 12px;
        }
        .browser-bar button:hover { background: #1d2436; color: #38bdf8; border-color: #38bdf8; }
        .btn-send-ai { background: #152b3c; color: #38bdf8; border-color: #296a8f; font-weight: bold; }
        paned > separator { background-color: #262e42; min-width: 3px; }
    """)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), css_prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )

    win = Gtk.Window(title="punkAI Studio 3.0 — Native Agentic IDE (100% punk)")
    win.set_default_size(1480, 900)

    paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
    win.add(paned)

    # Left/Main WebView: Claude/Antigravity Studio UI served from pure-punk generator
    studio_wv = WebKit2.WebView()
    studio_wv.get_settings().set_enable_javascript(True)
    studio_wv.get_settings().set_hardware_acceleration_policy(WebKit2.HardwareAccelerationPolicy.ON_DEMAND)
    studio_wv.load_uri(f"http://127.0.0.1:{port}/")
    paned.pack1(studio_wv, resize=True, shrink=False)

    # Right Pane: Real Embedded WebKit2 Browser controlled by User & AI!
    browser_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    bbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    bbar.get_style_context().add_class("browser-bar")

    browser_wv = WebKit2.WebView()
    bs = browser_wv.get_settings()
    bs.set_enable_javascript(True)
    bs.set_hardware_acceleration_policy(WebKit2.HardwareAccelerationPolicy.ON_DEMAND)

    btn_back = Gtk.Button(label="←")
    btn_back.connect("clicked", lambda _: browser_wv.go_back())
    btn_fwd = Gtk.Button(label="→")
    btn_fwd.connect("clicked", lambda _: browser_wv.go_forward())
    btn_rel = Gtk.Button(label="↻")
    btn_rel.connect("clicked", lambda _: browser_wv.reload())

    url_entry = Gtk.Entry()
    url_entry.set_text(app.browser_url)
    url_entry.set_hexpand(True)

    def on_url_activate(entry):
        u = entry.get_text().strip()
        if not u:
            return
        if " " in u or ("." not in u and not u.startswith("http")):
            u = f"https://duckduckgo.com/?q={urllib.parse.quote(u)}"
        elif not u.startswith(("http://", "https://")):
            u = "https://" + u
        browser_wv.load_uri(u)

    url_entry.connect("activate", on_url_activate)

    def on_send_page_to_ai(_btn):
        cur_u = browser_wv.get_uri() or app.browser_url
        cur_t = browser_wv.get_title() or cur_u
        def got_js(wv, res):
            try:
                val = wv.evaluate_javascript_finish(res)
                txt = val.to_string() if val else ""
            except Exception:
                txt = ""
            payload_js = f"window.__punkAttachBrowserPage && window.__punkAttachBrowserPage({json.dumps(cur_u)}, {json.dumps(cur_t)}, {json.dumps(txt[:5000])});"
            studio_wv.evaluate_javascript(payload_js, -1, None, None, None, None)
        browser_wv.evaluate_javascript("document.body ? document.body.innerText : ''", -1, None, None, None, got_js)

    btn_to_ai = Gtk.Button(label="👁️ Leer en punkAI")
    btn_to_ai.get_style_context().add_class("btn-send-ai")
    btn_to_ai.connect("clicked", on_send_page_to_ai)

    btn_hide = Gtk.Button(label="✕")
    btn_hide.connect("clicked", lambda _: browser_box.hide())

    for w in (btn_back, btn_fwd, btn_rel, url_entry, btn_to_ai, btn_hide):
        bbar.pack_start(w, w is url_entry, w is url_entry, 0)

    browser_box.pack_start(bbar, False, False, 0)
    browser_box.pack_start(browser_wv, True, True, 0)
    paned.pack2(browser_box, resize=True, shrink=True)
    paned.set_position(930)

    def on_uri_changed(wv, _pspec):
        u = wv.get_uri()
        if u:
            app.browser_url = u
            url_entry.set_text(u)
    browser_wv.connect("notify::uri", on_uri_changed)

    def nav_cb(url):
        def _do():
            if not browser_box.get_visible():
                browser_box.show_all()
                paned.set_position(int(win.get_allocated_width() * 0.62))
            url_entry.set_text(url)
            browser_wv.load_uri(url)
            return False
        GLib.idle_add(_do)

    def toggle_cb():
        def _do():
            if browser_box.get_visible():
                browser_box.hide()
            else:
                browser_box.show_all()
                paned.set_position(int(win.get_allocated_width() * 0.62))
            return False
        GLib.idle_add(_do)

    def read_cb():
        ev = threading.Event()
        holder = {"ok": False, "url": app.browser_url, "title": "", "text": ""}
        def _do():
            holder["url"] = browser_wv.get_uri() or app.browser_url
            holder["title"] = browser_wv.get_title() or holder["url"]
            def _fin(wv, res):
                try:
                    val = wv.evaluate_javascript_finish(res)
                    holder["text"] = (val.to_string() if val else "")[:5000]
                    holder["ok"] = bool(holder["text"].strip())
                except Exception:
                    holder["ok"] = False
                ev.set()
            browser_wv.evaluate_javascript("document.body ? document.body.innerText : ''", -1, None, None, None, _fin)
            return False
        GLib.idle_add(_do)
        ev.wait(timeout=3.0)
        return holder

    app.browser_nav_cb = nav_cb
    app.browser_toggle_cb = toggle_cb
    app.browser_read_cb = read_cb

    browser_wv.load_uri(app.browser_url)

    def on_destroy(_w):
        app.engine.shutdown()
        Gtk.main_quit()
    win.connect("destroy", on_destroy)

    win.show_all()
    Gtk.main()


def main():
    web_only = "--web" in sys.argv
    port = find_free_port(7860)
    project_dir = DEFAULT_PROJECT
    model_arg = None
    for i, a in enumerate(sys.argv[1:]):
        if a == "--project" and i + 2 < len(sys.argv):
            project_dir = sys.argv[i + 2]
        elif a == "--model" and i + 2 < len(sys.argv):
            model_arg = sys.argv[i + 2]
        elif a == "--port" and i + 2 < len(sys.argv):
            port = int(sys.argv[i + 2])

    app = StudioApp(project_dir)
    # Warm up the pure-punk GGUF engine in background so window opens in <100ms!
    threading.Thread(target=lambda: app.engine.start(model_filename=model_arg), daemon=True).start()

    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()
    print(f"[punkAI Studio 3.0] Servidor local listo en http://127.0.0.1:{port} (motor: punkai2 0-libc)")

    if web_only or not os.environ.get("DISPLAY"):
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            app.engine.shutdown()
            server.shutdown()
    else:
        try:
            run_gtk_desktop(app, port)
        finally:
            app.engine.shutdown()
            server.shutdown()


if __name__ == "__main__":
    main()
