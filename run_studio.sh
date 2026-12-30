#!/usr/bin/env bash
# ============================================================================
# punkAI Studio 3.0 — 100% Pure punk Native X11 Desktop AI IDE Launcher
# ZERO Python, ZERO GTK, ZERO WebKit, ZERO Electron, ZERO C, ZERO libc!
# ============================================================================
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
WORK_DIR="${1:-$(cd "$DIR/.." && pwd)}"
PUNK_BIN="$DIR/../punk"
if [ ! -x "$PUNK_BIN" ]; then
    PUNK_BIN="$(command -v punk || true)"
fi

cd "$DIR"

# Auto-compile pure-punk GGUF engine (punkai2) if missing or outdated
if [ ! -x "$DIR/punkai2" ] || [ "$DIR/punkai_gguf.pnk" -nt "$DIR/punkai2" ]; then
    echo "[punkAI Studio 3.0] Compilando motor AVX2 0-libc (punkai2)..."
    "$PUNK_BIN" punkai_gguf.pnk punkai2
fi

# Auto-compile pure-punk native X11 Studio GUI if missing or outdated
if [ ! -x "$DIR/punkai_studio" ] || \
   [ "$DIR/punkai_studio.pnk" -nt "$DIR/punkai_studio" ] || \
   [ "$DIR/studio_gfx.pnk" -nt "$DIR/punkai_studio" ] || \
   [ "$DIR/studio_web.pnk" -nt "$DIR/punkai_studio" ] || \
   [ "$DIR/studio_agent.pnk" -nt "$DIR/punkai_studio" ]; then
    echo "[punkAI Studio 3.0] Compilando IDE gráfico nativo X11 0-libc (punkai_studio)..."
    "$PUNK_BIN" punkai_studio.pnk punkai_studio
fi

# Auto-download default Dolphin 3.0 Llama-3.2 3B Libre GGUF if no model present
mkdir -p "$DIR/models"
if ! ls "$DIR/models/"*.gguf >/dev/null 2>&1; then
    echo "[punkAI Studio 3.0] Descargando Dolphin 3.0 Llama-3.2 3B Libre (Q4_K_M, 1.9 GB)..."
    curl -fL --progress-bar \
        "https://huggingface.co/bartowski/Dolphin3.0-Llama3.2-3B-GGUF/resolve/main/Dolphin3.0-Llama3.2-3B-Q4_K_M.gguf" \
        -o "$DIR/models/Dolphin3.0-Llama3.2-3B-Q4_K_M.gguf"
fi

# Locate X11 MIT-MAGIC-COOKIE-1 auth file cleanly (supports Xorg & Xwayland)
XAUTH="${XAUTHORITY:-}"
if [ -z "$XAUTH" ] || [ ! -r "$XAUTH" ]; then
    XAUTH="$(ls -t /run/user/$(id -u)/.mutter-Xwaylandauth.* 2>/dev/null | head -n 1 || true)"
fi
if [ -z "$XAUTH" ] || [ ! -r "$XAUTH" ]; then
    XAUTH="${HOME}/.Xauthority"
fi

echo "[punkAI Studio 3.0] Lanzando ventana nativa X11 (100% punk · 0 libc · 0 Python)"
exec "$DIR/punkai_studio" "$XAUTH" "$WORK_DIR" "$DIR"
