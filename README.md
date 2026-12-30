# punkAI 2.0 — 100% Pure `punk` Native GGUF LLM Inference Engine

**A complete, ultra-lightweight multi-core GGUF v3 LLM inference engine (Qwen2.5 / Llama-3 / Llama-2), full 151K GPT-2/Qwen2 byte-level BPE tokenizer, and Q8_0 quantizer written 100% in [`punk`](https://github.com/punklang-dev/punk) — ZERO C, ZERO `libc`, ZERO `libm`, ZERO `libpthread`, ZERO Python, ZERO PyTorch, ZERO LLVM.**

Designed to run modern, capable LLMs smoothly on ordinary laptops without high RAM usage, fan noise, or gigabytes of runtime bloat:

- **GGUF Engine binary (`punkai2`)**: **40 KB** static Linux x86-64 ELF64 (`ldd punkai2` → *not a dynamic executable*)
- **Cold-start load time**: **~29–31 ms** for a 409 MiB `Qwen2.5-0.5B-Instruct-Q4_0.gguf` model + 151,936-token vocab + 151,387 BPE merges + persistent thread pool via zero-copy Linux `SYS_mmap`
- **Peak memory (RSS)**: **~358 MB** (smaller than the 409 MiB file on disk thanks to demand-paged zero-copy `mmap` and a compact KV-cache)
- **Zero-`libc` multi-threading**: Persistent thread pool built directly on raw Linux `SYS_clone` + `SYS_futex` with **lock-free atomic `lock xadd` dynamic work-stealing** (auto-balances hybrid Intel P-cores + E-cores with zero idle CPU burn)
- **Hardware SIMD kernels (`selfhost/ml_rt_v2.pnk`)**: 4-row unrolled **AVX2 + F16C + FMA** `Q4_0` & `Q8_0` (`vpabsb` + `vpsignb` + `vpmaddubsw`, zero inner horizontal-add stalls), `F32`, `F16`, `Q6_K`, 8-wide AVX2 minimax-polynomial **SwiGLU**, AVX2 **NEOX RoPE**, and register-resident AVX2 **GQA Attention + Softmax**

---

## Real Benchmarks — `punkAI 2.0` (`Qwen2.5-0.5B-Instruct-Q4_0.gguf`, 408.9 MiB)

Measured on a 15W laptop CPU (**Intel Core i7-1255U**, 2 P-cores + 8 E-cores, no GPU), 3-run median (`temp=0`, 74 decoded tokens, `max_ctx=2048`):

| Threads | Cold Load | Prefill (41 tok) | Decode Median | Decode Peak | Peak RAM (RSS) | Notes |
|---:|---:|---:|---:|---:|---:|---|
| **1** | 30 ms | 829 ms | **33.6 tok/s** | 34.0 tok/s | 358.1 MB | Single core, whisper-quiet |
| **2** | 29 ms | 454 ms | **58.6 tok/s** | 58.6 tok/s | 358.1 MB | 1.74× scaling |
| **4** *(default)* | **29 ms** | **359 ms** | **69.4 tok/s** | **72.2 tok/s** | **357.9 MB** | Best cool/silent laptop balance |
| **6** | **31 ms** | **322 ms** | **76.9 tok/s** | **78.3 tok/s** | **357.7 MB** | 98% of laptop DRAM bandwidth |
| **8** | 33 ms | 319 ms | 70.8 tok/s | 78.4 tok/s | 357.5 MB | Up to **79.8 tok/s** single-run peak |
| **10** | 36 ms | 387 ms | **78.2 tok/s** | **79.1 tok/s** | **357.3 MB** | Saturated laptop DRAM controller (~27.4 GB/s) |

> **Why does speed plateau near ~78–80 tok/s?** Each decoded token streams **345.6 MB** of weights (`201.0 MB` across 24 `Q4_0` layers + `144.6 MB` for the 151,936-row `Q8_0` output head). At `79.3 tok/s`, `punkAI 2.0` sustains **27.4 GB/s** of effective memory throughput — saturating the laptop's physical dual-channel DRAM controller with a 40 KB zero-`libc` binary.

---

## Real Benchmarks — `punkAI 1.0` (`stories15M`, Single-Core vs `llama2.c`)

Single-core Intel i7-1255U, 200 tokens, best-of-5:

| Engine | Binary Size | Runtime Dependencies | Model Format / Size | Median Speed | Peak Speed |
|---|---|---|---|---|---|
| **`punkAI` Q8_0** (pure `punk`) | **28 KB static** | **0 (no `libc`, no `libm`)** | `stories15M.pq8` (**17.1 MB**, -71%) | **507.2 tok/s** | **516.4 tok/s** |
| **`punkAI` f32** (pure `punk`) | **28 KB static** | **0 (no `libc`, no `libm`)** | `stories15M.bin` (60.8 MB) | **302.0 tok/s** | **302.9 tok/s** |
| Karpathy `llama2.c` (`gcc -O3 -march=native -ffast-math`) | 48 KB dynamic | GCC + `libc` + `libm` | `stories15M.bin` (60.8 MB) | 310.9 tok/s | 311.9 tok/s |

- **100% token-for-token identical** greedy output (`temp=0`) to Karpathy's `llama2.c` on `stories15M.bin`.

---

## Quick Start — Interactive GGUF Chat (`punkAI 2.0`)

```bash
# 1. Install punk compiler (0 dependencies)
curl -fsSL https://raw.githubusercontent.com/punklang-dev/punk/main/install.sh | sh

# 2. Clone punkAI and launch Spanish/English interactive chat!
#    (auto-compiles punkai2 & downloads Qwen2.5-0.5B-Instruct Q4_0 ~409 MiB)
git clone https://github.com/punklang-dev/punkAI.git
cd punkAI
./run_chat.sh
```

Inside interactive chat (`-i`):
- Persistent multi-turn KV-cache memory across turns (only new user tokens are prefilled!)
- Type `/reset` to clear conversation context
- Press Enter on an empty line to exit cleanly

### Direct CLI Usage (`punkai2`)

```bash
# Single prompt (4 threads, max 160 tokens, temp 0.50)
./punkai2 models/qwen2.5-0.5b-instruct-q4_0.gguf "¿Qué es un compilador en informática?" 160 4 50

# High-speed 6-thread interactive chat (~77 tok/s)
./punkai2 models/qwen2.5-0.5b-instruct-q4_0.gguf -i 200 6 50

# Compatible with larger GGUF Q4_0 / Q8_0 / Q6_K / F16 Qwen2.5 & Llama-3 models too!
./punkai2 /path/to/qwen2.5-1.5b-instruct-q4_0.gguf -i 256 6 50
```

CLI signature:
```bash
./punkai2 <model.gguf> [prompt|-i] [max_tokens=160] [threads=4] [temp_x100=60]
```

### Legacy `stories15M` Demo (`punkAI 1.0`)

```bash
./run_demo.sh "Once upon a time, a tiny robot discovered"
```

---

## Architecture (100% Pure `punk`)

| File | Role |
|---|---|
| `punkai_gguf.pnk` | **punkAI 2.0** GGUF engine: Qwen2.5 & Llama-3 Transformer forward pass, QKV biases, NEOX & interleaved RoPE, register-resident AVX2 GQA attention, AVX2 SwiGLU, 64-token deduplicated repetition penalty, top-32 temperature sampling, persistent multi-turn ChatML KV-cache (`-i` + `/reset`) |
| `gguf.pnk` | Zero-copy `mmap` **GGUF v3** binary parser with FNV-1a metadata/tensor resolution (`F32`, `F16`, `Q4_0`, `Q8_0`, `Q6_K`, tied/untied embeddings) |
| `bpe_gguf.pnk` | Full **GPT-2 / Qwen2.5 byte-level BPE tokenizer**: exact `bytes_to_unicode` tables, Qwen2 pre-tokenizer (UTF-8 letters, single digits, punctuation, newlines), 524,288-slot O(1) vocab & merge-rank hash tables, streaming UTF-8 decoder |
| `run_chat.sh` | One-command build, Apache-2.0 `Qwen2.5-0.5B-Instruct-Q4_0.gguf` download, and interactive chat launcher |
| `punkai.pnk` / `tokenizer.pnk` / `quantize.pnk` | **punkAI 1.0** `llama2.c`-compatible engine (28 KB) + 6.1 KB AVX2 Q8_0 quantizer (516 tok/s on `stories15M`) |

## License

Dual-licensed under **MIT OR Apache-2.0** (matching `punk`).
