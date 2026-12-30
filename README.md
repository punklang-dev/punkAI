# punkAI Studio 3.0 — Local Agentic IDE + 50 KB Pure `punk` GGUF LLM Engine

**A Claude / Antigravity-style local desktop AI IDE with live Internet RAG, a real embedded WebKit2 Browser controlled by both you and the AI, real Project File Explorer, Code Editor, and Project Terminal — powered by a 50 KB 100% pure [`punk`](https://github.com/punklang-dev/punk) GGUF inference engine (ZERO C, ZERO `libc`, ZERO `libm`, ZERO `libpthread`, ZERO PyTorch, ZERO LLVM).**

---

## Highlights (`punkAI Studio 3.0`)

- **Claude / Antigravity Native Desktop IDE** (`ai/run_studio.sh`):
  - **100% Pure `punk` UI Generator** (`studio_gen.pnk`, `0 libc` static binary) + **Native GTK3 + Dual WebKit2 4.1 Desktop Window** (no Electron!).
  - **Real Embedded Live Browser**: Full JS/CSS WebKit2 browser side-by-side with the chat — when the AI searches the web or opens a URL, the browser navigates live in front of you; click **👁️ Leer en punkAI** anytime to send any page you're viewing directly into the AI's context.
  - **Live Internet Access (Auto-RAG + Tool Calling)**: Wikipedia ES/EN + DuckDuckGo Lite live web search + web page extraction (0 API keys!) — gives 3B local models up-to-date real-world knowledge without hallucinations.
  - **Projects, File Explorer, Code Editor & Terminal**: Switch or create real workspaces on disk, browse/edit/save files, attach files to chat, compile `.pnk` programs, and let the agent create files and run commands via ReAct tool calls (`[[WEB_SEARCH]]`, `[[BROWSE]]`, `[[LIST_FILES]]`, `[[READ_FILE]]`, `[[WRITE_FILE]]`, `[[RUN_CMD]]`).
  - **Open, Unfiltered Local Model Freedom**: Supports **Dolphin 3.0 Llama-3.2 3B** (open-weights, direct, non-preachy, trained for tool-use), **Qwen2.5-3B-Instruct**, **Llama-3.2-3B-Instruct**, **Qwen2.5-0.5B Turbo**, or any `.gguf` on disk with full editable system prompt!
- **50 KB Zero-`libc` GGUF v3 Multi-Core Engine (`punkai2`)**:
  - Persistent `--studio` streaming daemon (loads 2.0 GiB GGUF in **~30 ms**, 0 ms reload between turns).
  - Native **AVX2 + F16C + FMA** kernels (`selfhost/ml_rt_v2.pnk`): **`Q4_K`** (GGML 12), **`Q6_K`** (GGML 14), **`Q4_0`**, **`Q8_0`**, **`F16`**, **`F32`**, 8-wide AVX2 **SwiGLU**, **NEOX RoPE**, and register-resident **GQA Attention**.
  - **Zero-`libc` Lock-Free Work-Stealing Thread Pool** (`SYS_clone` + `SYS_futex` + atomic `lock xadd`) balancing hybrid Intel P-cores + E-cores with 0% idle CPU.

---

## Real Benchmarks (15W Laptop CPU: Intel Core i7-1255U, No GPU)

| Model (GGUF) | Quant | Cold Load | Decode Speed | Peak RAM (RSS) | Use Case |
|---|---|---:|---:|---:|---|
| **Dolphin 3.0 Llama-3.2 3B** | `Q4_K_M` (1.92 GiB) | **58 ms** | **9.8–10.4 tok/s** (6 th) | **2,004 MB** | Libre, español fluido, Tool-Use |
| **Qwen2.5-3B-Instruct** | `Q4_K_M` (2.00 GiB) | **30 ms** | **9.2–12.4 tok/s** (6–8 th) | **1,871 MB** | Código, lógica, RAG web |
| **Qwen2.5-0.5B-Instruct** | `Q4_0` (409 MiB) | **29 ms** | **76.9–79.8 tok/s** (6–10 th) | **358 MB** | Modo turbo ultra-ligero |
| **Llama-2 `stories15M`** (v1.0) | `Q8_0` (17.1 MB) | **1.5 ms** | **507–516 tok/s** (1 th) | **24 MB** | Benchmark vs `llama2.c` (311 tok/s) |

---

## Quick Start

```bash
# 1. Install punk compiler (0 dependencies)
curl -fsSL https://raw.githubusercontent.com/punklang-dev/punk/main/install.sh | sh

# 2. Clone punkAI and launch punkAI Studio 3.0 (Desktop IDE + Embedded Browser!)
git clone https://github.com/punklang-dev/punkAI.git
cd punkAI
./run_studio.sh

# Or launch in web-only mode (accessible at http://127.0.0.1:7860)
./run_studio.sh --web

# Or pure CLI terminal chat (0 Python, 0 GTK, 100% pure punk 50 KB binary!)
./run_chat.sh
```

---

## Architecture

| File | Role |
|---|---|
| `punkai_gguf.pnk` | **50 KB 0-`libc` pure `punk` GGUF engine**: Qwen2.5, Dolphin 3.0 & Llama-3.2 inference, Min-P + repetition penalty, persistent `--studio` streaming daemon + `-i` CLI chat |
| `gguf.pnk` | Zero-copy `mmap` **GGUF v3** loader (`F32`, `F16`, `Q4_0`, `Q8_0`, `Q4_K`, `Q6_K`, ChatML & Llama-3 auto-detection) |
| `bpe_gguf.pnk` | Full **151K GPT-2 / Qwen2 / Llama-3 byte-level BPE tokenizer** in pure `punk` |
| `studio_gen.pnk` (`studio_html/css/js.pnk`) | **100% pure `punk` 0-`libc` Studio UI generator** emitting the Claude/Antigravity interface |
| `punkai_studio.py` | Thin native **GTK3 + Dual WebKit2 4.1** desktop host + local Agentic Tool Orchestrator (Wikipedia/DuckDuckGo live search, live browser bridge, sandboxed project files & terminal) |
| `run_studio.sh` / `run_chat.sh` | One-command launchers for Desktop Studio IDE and pure-`punk` CLI chat |
| `punkai.pnk` / `tokenizer.pnk` / `quantize.pnk` | **punkAI 1.0** `llama2.c`-compatible engine (28 KB) + 6.1 KB AVX2 Q8_0 quantizer (516 tok/s) |

## License

Dual-licensed under **MIT OR Apache-2.0** (matching `punk`).
