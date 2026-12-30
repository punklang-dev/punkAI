# punkAI 2.0 — 100% Pure `punk` Native GGUF LLM Inference Engine

**A complete, ultra-lightweight multi-core GGUF v3 LLM inference engine (`Qwen2.5` & `Llama-3.2` / `Llama-2`), full 151K GPT-2/Qwen2 byte-level BPE tokenizer, and Q8_0 quantizer written 100% in [`punk`](https://github.com/punklang-dev/punk) — ZERO C, ZERO `libc`, ZERO `libm`, ZERO `libpthread`, ZERO Python, ZERO PyTorch, ZERO LLVM.**

Designed to run real, modern LLMs smoothly on ordinary laptops without high RAM usage, GPU requirements, or gigabytes of runtime bloat:

- **GGUF Engine binary (`punkai2`)**: **46 KB** static Linux x86-64 ELF64 (`ldd punkai2` → *not a dynamic executable*)
- **Cold-start load time**: **~30 ms** for a full **2.0 GiB `Qwen2.5-3B-Instruct-Q4_K_M.gguf`** model + 151,936 vocab + 151,387 BPE merges + persistent thread pool via zero-copy Linux `SYS_mmap`
- **All major GGUF quantization formats natively in AVX2 (`selfhost/ml_rt_v2.pnk`)**: **`Q4_K`** (GGML 12), **`Q6_K`** (GGML 14), **`Q4_0`** (GGML 2), **`Q8_0`** (GGML 8), **`F16`** (F16C), and **`F32`** — plus 8-wide AVX2 minimax-polynomial **SwiGLU**, AVX2 **NEOX RoPE**, and register-resident AVX2 **GQA Attention + Softmax**
- **Zero-`libc` multi-threading**: Persistent thread pool built directly on raw Linux `SYS_clone` + `SYS_futex` with **lock-free atomic `lock xadd` dynamic work-stealing** (auto-balances hybrid Intel P-cores + E-cores and drops to 0% idle CPU)
- **Clean multi-turn chat**: Automatic **Qwen2.5 ChatML** and **Llama-3.2 Instruct** template detection, persistent KV-cache with `/reset`, **Min-P (0.06)** filtering, and deduplicated 64-token repetition penalty (`1.12`)

---

## Real Benchmarks (15W Laptop CPU: Intel Core i7-1255U, No GPU)

### 1. `Qwen2.5-3B-Instruct-Q4_K_M.gguf` (3.1B params, 2.0 GiB, `Q4_K` + `Q6_K` + `F32`)

| Threads | Cold Load | Decode Speed | Peak RAM (RSS) | Notes |
|---:|---:|---:|---:|---|
| **4** | 40 ms | **7.8 tok/s** | **1,869 MB** | Quiet laptop mode |
| **6** *(default)* | **31 ms** | **9.2–10.4 tok/s** | **1,871 MB** | Balanced speed & thermals |
| **8** | **30–35 ms** | **10.7–12.4 tok/s** | **1,899 MB** | Smooth real-time streaming |

### 2. `Qwen2.5-0.5B-Instruct-Q4_0.gguf` (0.5B params, 408.9 MiB, ultra-light mode)

3-run median (`temp=0`, 74 decoded tokens):

| Threads | Cold Load | Prefill (41 tok) | Decode Median | Decode Peak | Peak RAM (RSS) |
|---:|---:|---:|---:|---:|---:|
| **1** | 30 ms | 829 ms | **33.6 tok/s** | 34.0 tok/s | 358.1 MB |
| **2** | 29 ms | 454 ms | **58.6 tok/s** | 58.6 tok/s | 358.1 MB |
| **4** | **29 ms** | **359 ms** | **69.4 tok/s** | **72.2 tok/s** | **357.9 MB** |
| **6** | **31 ms** | **322 ms** | **76.9 tok/s** | **78.3 tok/s** | **357.7 MB** |
| **8–10** | 33–36 ms | 319 ms | **78.2 tok/s** | **79.8 tok/s** | **357.3 MB** |

### 3. `punkAI 1.0` (`stories15M`, Single-Core vs Karpathy `llama2.c`)

| Engine | Binary Size | Runtime Dependencies | Model Format / Size | Median Speed | Peak Speed |
|---|---|---|---|---|---|
| **`punkAI` Q8_0** (pure `punk`) | **28 KB static** | **0 (no `libc`, no `libm`)** | `stories15M.pq8` (**17.1 MB**, -71%) | **507.2 tok/s** | **516.4 tok/s** |
| **`punkAI` f32** (pure `punk`) | **28 KB static** | **0 (no `libc`, no `libm`)** | `stories15M.bin` (60.8 MB) | **302.0 tok/s** | **302.9 tok/s** |
| Karpathy `llama2.c` (`gcc -O3 -march=native -ffast-math`) | 48 KB dynamic | GCC + `libc` + `libm` | `stories15M.bin` (60.8 MB) | 310.9 tok/s | 311.9 tok/s |

---

## Quick Start — Interactive GGUF Chat (`punkAI 2.0`)

```bash
# 1. Install punk compiler (0 dependencies)
curl -fsSL https://raw.githubusercontent.com/punklang-dev/punk/main/install.sh | sh

# 2. Clone punkAI and launch interactive chat!
git clone https://github.com/punklang-dev/punkAI.git
cd punkAI

# Default: Qwen2.5-3B-Instruct Q4_K_M (~2.0 GiB, smart Spanish/English, ~10-12 tok/s)
./run_chat.sh

# Meta Llama-3.2-3B-Instruct Q4_K_M (~1.9 GiB, great everyday Spanish!)
./run_chat.sh --llama3

# Ultra-light mode: Qwen2.5-0.5B-Instruct Q4_0 (~409 MiB, 358 MB RAM, ~75 tok/s)
./run_chat.sh --lite
```

Inside interactive chat (`-i`):
- Persistent multi-turn KV-cache memory across turns (only new user tokens are prefilled!)
- Type `/reset` to clear conversation context
- Press Enter on an empty line to exit cleanly

### Direct CLI Usage (`punkai2`)

```bash
./punkai2 <model.gguf> [prompt|-i] [max_tokens=256] [threads=6] [temp_x100=40]
```

---

## Architecture (100% Pure `punk`)

| File | Role |
|---|---|
| `punkai_gguf.pnk` | **punkAI 2.0** GGUF engine: Qwen2.5 & Llama-3.2 Transformer forward pass, QKV biases, NEOX & interleaved RoPE, AVX2 GQA attention, AVX2 SwiGLU, Min-P (0.06) + 64-token repetition penalty, persistent multi-turn ChatML & Llama-3 KV-cache (`-i` + `/reset`) |
| `gguf.pnk` | Zero-copy `mmap` **GGUF v3** binary parser with FNV-1a metadata/tensor resolution (`F32`, `F16`, `Q4_0`, `Q8_0`, `Q4_K`, `Q6_K`, tied/untied embeddings, ChatML & Llama-3 special token auto-detection) |
| `bpe_gguf.pnk` | Full **GPT-2 / Qwen2.5 / Llama-3 byte-level BPE tokenizer**: exact `bytes_to_unicode` tables, Qwen2 pre-tokenizer (UTF-8 letters, single digits, punctuation, newlines), 524,288-slot O(1) vocab & merge-rank hash tables, streaming UTF-8 decoder |
| `run_chat.sh` | One-command build, model download (`3b` default, `--llama3`, `--lite`), and interactive chat launcher |
| `punkai.pnk` / `tokenizer.pnk` / `quantize.pnk` | **punkAI 1.0** `llama2.c`-compatible engine (28 KB) + 6.1 KB AVX2 Q8_0 quantizer (516 tok/s on `stories15M`) |

## License

Dual-licensed under **MIT OR Apache-2.0** (matching `punk`).
