#!/bin/sh
# run_demo.sh — Build punkAI & quantize, download Llama-2 stories15M, quantize to Q8_0, and stream at 500+ tok/s!
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

PUNK=""
if command -v punk >/dev/null 2>&1; then PUNK="punk"
elif [ -x "../punk" ]; then PUNK="../punk"
else
    echo "ERROR: punk compiler not found. Install via:"
    echo "  curl -fsSL https://raw.githubusercontent.com/punklang-dev/punk/main/install.sh | sh"
    exit 1
fi

echo "[1/4] Compiling punkAI (0 C, 0 libc, AVX2+FMA)..."
"$PUNK" punkai.pnk punkai
"$PUNK" quantize.pnk quantize
ls -lh punkai quantize

mkdir -p models
if [ ! -f models/tokenizer.bin ]; then
    echo "[2/4] Downloading SentencePiece tokenizer.bin (424 KB)..."
    curl -fsSL "https://raw.githubusercontent.com/karpathy/llama2.c/master/tokenizer.bin" -o models/tokenizer.bin
fi
if [ ! -f models/stories15M.bin ]; then
    echo "[2/4] Downloading Llama-2 stories15M.bin (58 MB)..."
    curl -fsSL "https://huggingface.co/karpathy/tinyllamas/resolve/main/stories15M.bin" -o models/stories15M.bin
fi
if [ ! -f models/stories15M.pq8 ]; then
    echo "[3/4] Quantizing stories15M.bin -> stories15M.pq8 (Q8_0, 71% smaller)..."
    ./quantize models/stories15M.bin models/stories15M.pq8
fi

PROMPT="${1:-Once upon a time, a tiny robot discovered}"
echo "[4/4] Generating live with punkAI Q8_0 (17 MB model, 28 KB static binary):"
echo "-------------------------------------------------------------------------"
./punkai models/stories15M.pq8 models/tokenizer.bin "$PROMPT" 200 80
