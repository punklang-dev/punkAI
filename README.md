# punkAI — 100% Pure `punk` Transformer LLM Inference Engine

**A complete Llama-2 Transformer inference engine, SentencePiece BPE tokenizer, and Q8_0 model quantizer written 100% in [`punk`](https://github.com/punklang-dev/punk) — ZERO C, ZERO `libc`, ZERO `libm`, ZERO Python, ZERO PyTorch, ZERO LLVM.**

- **Engine binary size**: **28 KB** static Linux x86-64 ELF64 (`ldd punkai` → *not a dynamic executable*)
- **Quantizer binary size**: **6.1 KB** static Linux x86-64 ELF64 (`quantize.pnk`)
- **Cold-start load time**: **~1.5 ms** via zero-copy raw Linux `SYS_mmap`
- **Hardware acceleration**: Native **256-bit AVX2 + FMA** 4-row matrix-vector multiply, **AVX2 Q8_0** block dot-product (`36 B / 32 weights`), AVX2 RMSNorm/AXPY, and hardware **x87** `exp`/`sin`/`cos`/`pow` (`selfhost/ml_rt.pnk`)

---

## Real Benchmarks (Single-Core Intel i7-1255U, `stories15M`, 200 Tokens, Best-of-5)

| Engine | Binary Size | Runtime Dependencies | Model Format / Size | Median Speed | Peak Speed |
|---|---|---|---|---|---|
| **`punkAI` Q8_0** (pure `punk`) | **28 KB static** | **0 (no `libc`, no `libm`)** | `stories15M.pq8` (**17.1 MB**, -71%) | **507.2 tok/s** | **516.4 tok/s** |
| **`punkAI` f32** (pure `punk`) | **28 KB static** | **0 (no `libc`, no `libm`)** | `stories15M.bin` (60.8 MB) | **302.0 tok/s** | **302.9 tok/s** |
| Karpathy `llama2.c` (`gcc -O3 -march=native -ffast-math`) | 48 KB dynamic | GCC + `libc` + `libm` | `stories15M.bin` (60.8 MB) | 310.9 tok/s | 311.9 tok/s |

- **100% token-for-token identical** greedy output (`temp=0`) to Karpathy's `llama2.c` on `stories15M.bin`.
- **`quantize`** converts `stories15M.bin` (`60,816,028 B`) → `stories15M.pq8` (`17,101,504 B`, **71% smaller**) in **23 ms**.

---

## Architecture (100% Pure `punk`)

| File | Role |
|---|---|
| `punkai.pnk` | Full Llama-2 Transformer forward pass (RMSNorm, GQA Multi-Head Attention + KV-Cache, cached RoPE, SwiGLU FFN, temperature & argmax sampling, streaming CLI + `-i` interactive chat) |
| `tokenizer.pnk` | Zero-copy `mmap` SentencePiece `tokenizer.bin` loader, 65,536-slot FNV-1a hash table, greedy BPE encoder, streaming UTF-8 / `<0xHH>` decoder |
| `quantize.pnk` | Hardware AVX2 Q8_0 model quantizer (`f32 .bin` → 3.55× smaller `PUNKQ8 .pq8`) |
| `run_demo.sh` | One-command build, model download (`stories15M`), Q8_0 quantization, and live generation |

---

## Quick Start

```bash
# 1. Install punk compiler (450 KB static binary, 0 dependencies)
curl -fsSL https://raw.githubusercontent.com/punklang-dev/punk/main/install.sh | sh

# 2. Clone & run the full demo (compiles punkAI + quantize, downloads stories15M, quantizes & generates!)
git clone https://github.com/punklang-dev/punkAI.git
cd punkAI
./run_demo.sh "Once upon a time, a tiny robot discovered"
```

### Interactive Chat / Prompt Mode

```bash
./punkai models/stories15M.pq8 models/tokenizer.bin -i 200 80
```

### Direct CLI Arguments

```bash
./punkai <model.bin|model.pq8> <tokenizer.bin> [prompt|-i] [steps] [temp_x100] [seed]
```

## License

Dual-licensed under **MIT OR Apache-2.0** (matching `punk`).
