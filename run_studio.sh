#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

mkdir -p models studio

# 1. Auto-compile pure-punk 50 KB 0-libc GGUF engine if needed
if [ ! -x ./punkai2 ] || [ punkai_gguf.pnk -nt ./punkai2 ] || [ gguf.pnk -nt ./punkai2 ] || [ bpe_gguf.pnk -nt ./punkai2 ]; then
    echo "[punkAI Studio 3.0] Compilando motor punkai2 (100% punk puro, 0 libc)..."
    ../punk punkai_gguf.pnk punkai2
fi

# 2. Auto-compile & run pure-punk 0-libc Studio UI generator if needed
if [ ! -f studio/index.html ] || [ studio_gen.pnk -nt studio/index.html ] || [ studio_html.pnk -nt studio/index.html ] || [ studio_css.pnk -nt studio/style.css ] || [ studio_js.pnk -nt studio/app.js ]; then
    echo "[punkAI Studio 3.0] Generando interfaz gráfica en punk puro (0 libc)..."
    ../punk studio_gen.pnk studio_gen
    ./studio_gen
fi

# 3. Ensure at least one open GGUF model is present (prefers Dolphin 3.0 3B Libre)
if ! ls models/*.gguf >/dev/null 2>&1; then
    echo "[punkAI Studio 3.0] Descargando Dolphin 3.0 Llama-3.2 3B Q4_K_M (~1.92 GiB, modelo libre)..."
    curl -L --progress-bar \
        "https://huggingface.co/bartowski/Dolphin3.0-Llama3.2-3B-GGUF/resolve/main/Dolphin3.0-Llama3.2-3B-Q4_K_M.gguf" \
        -o models/Dolphin3.0-Llama3.2-3B-Q4_K_M.gguf
fi

exec python3 ./punkai_studio.py "$@"
