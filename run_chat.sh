#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

MODEL="${1:-models/qwen2.5-0.5b-instruct-q4_0.gguf}"
THREADS="${2:-4}"
MAX_TOKS="${3:-180}"
TEMP="${4:-50}"

mkdir -p models

if [ ! -x ./punkai2 ] || [ punkai_gguf.pnk -nt ./punkai2 ] || [ gguf.pnk -nt ./punkai2 ] || [ bpe_gguf.pnk -nt ./punkai2 ]; then
    echo "[punkAI 2.0] Compilando punkai2 (100% punk puro, 0 libc)..."
    ../punk punkai_gguf.pnk punkai2
fi

if [ "$MODEL" = "models/qwen2.5-0.5b-instruct-q4_0.gguf" ] && [ ! -f "$MODEL" ]; then
    echo "[punkAI 2.0] Descargando Qwen2.5-0.5B-Instruct Q4_0 (~409 MiB, licencia Apache-2.0)..."
    curl -L --progress-bar \
        "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_0.gguf" \
        -o "$MODEL"
fi

exec ./punkai2 "$MODEL" -i "$MAX_TOKS" "$THREADS" "$TEMP"
