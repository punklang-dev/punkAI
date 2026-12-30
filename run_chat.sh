#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

MODE="${1:-3b}"
THREADS="${2:-6}"
MAX_TOKS="${3:-256}"
TEMP="${4:-40}"

mkdir -p models

if [ ! -x ./punkai2 ] || [ punkai_gguf.pnk -nt ./punkai2 ] || [ gguf.pnk -nt ./punkai2 ] || [ bpe_gguf.pnk -nt ./punkai2 ]; then
    echo "[punkAI 2.0] Compilando punkai2 (100% punk puro, 0 libc)..."
    ../punk punkai_gguf.pnk punkai2
fi

if [ "$MODE" = "--lite" ] || [ "$MODE" = "0.5b" ]; then
    MODEL="models/qwen2.5-0.5b-instruct-q4_0.gguf"
    URL="https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_0.gguf"
    LABEL="Qwen2.5-0.5B-Instruct Q4_0 (~409 MiB, modo ultra-ligero)"
elif [ "$MODE" = "3b" ] || [ "$MODE" = "--smart" ]; then
    MODEL="models/qwen2.5-3b-instruct-q4_k_m.gguf"
    URL="https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf"
    LABEL="Qwen2.5-3B-Instruct Q4_K_M (~2.0 GiB, licencia Apache-2.0)"
elif [ "$MODE" = "--llama3" ] || [ "$MODE" = "llama3" ]; then
    MODEL="models/Llama-3.2-3B-Instruct-Q4_K_M.gguf"
    URL="https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q4_K_M.gguf"
    LABEL="Llama-3.2-3B-Instruct Q4_K_M (~1.9 GiB)"
else
    MODEL="$MODE"
    URL=""
    LABEL="$MODE"
fi

if [ -n "$URL" ] && [ ! -f "$MODEL" ]; then
    echo "[punkAI 2.0] Descargando $LABEL..."
    curl -L --progress-bar "$URL" -o "$MODEL"
fi

exec ./punkai2 "$MODEL" -i "$MAX_TOKS" "$THREADS" "$TEMP"
