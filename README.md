# punkAI Studio 3.0 — 100% Pure `punk` Native AI Desktop IDE & GGUF LLM Engine

**Zero Python · Zero GTK · Zero WebKit · Zero Electron · Zero C · Zero `libc` · Zero `libX11` · Zero OpenSSL · Zero `curl`**

![punkAI Studio 3.0 Native X11 Screenshot](assets/punkai_studio_3.0.png)

`punkAI Studio 3.0` is a complete Claude / Antigravity-style AI desktop environment and multi-core quantized LLM inference engine compiled 100% by the self-hosted [`punk`](https://github.com/punklang-dev/punk) compiler into two tiny static Linux ELF64 binaries:

| Binary | Size | `ldd` Dependencies | What It Does |
|---|---:|---|---|
| **`punkai_studio`** | **257 KB** | `not a dynamic executable` (**0 libc**) | Full native X11 desktop IDE (3-pane Claude/Antigravity UI, 8-bit AA Spanish Noto Sans typography, integrated TLS 1.3 Web Browser, live Project File Explorer, Code Editor with `.pnk` runner, Project Terminal) |
| **`punkai2`** | **50 KB** | `not a dynamic executable` (**0 libc**) | Multi-core AVX2 + F16C + FMA GGUF v3 LLM engine (`F32`, `F16`, `Q4_0`, `Q8_0`, `Q4_K`, `Q6_K`) with lock-free `SYS_clone` + `SYS_futex` work-stealing thread pool |

## Quick Start

```bash
./run_studio.sh
```

`run_studio.sh` automatically compiles `punkai2` and `punkai_studio` (if needed), downloads **Dolphin 3.0 Llama-3.2 3B Libre (Q4_K_M, 1.9 GB)** if no GGUF model is present in `models/`, locates your X11 auth cookie (`$XAUTHORITY`), and opens the native desktop window.

For CLI chat without GUI:
```bash
./run_chat.sh
```

## Highlights

- **Unrestricted Local Intelligence**: Runs **Dolphin 3.0 Llama-3.2 3B (`Q4_K_M`)** (open, direct, fluent Spanish, zero boilerplate refusals), **Qwen2.5 3B Instruct (`Q4_K_M`)**, and **Qwen2.5 0.5B Turbo (`Q4_0`, ~78 tok/s)** — hot-swappable in 1 click from the sidebar!
- **Real Performance on Standard Laptop CPUs (No GPU Required)** (Intel Core i7-1255U, 15 GB RAM):
  - `Dolphin 3.0 Llama-3.2 3B (Q4_K_M)`: **~46 ms load** · **9.2–10.4 tok/s** · **2.0 GB RAM**
  - `Qwen2.5 3B Instruct (Q4_K_M)`: **~30 ms load** · **9.2–12.4 tok/s** · **1.87 GB RAM**
  - `Qwen2.5 0.5B Instruct (Q4_0)`: **~29 ms load** · **77–80 tok/s** · **358 MB RAM**
- **100% Native TLS 1.3 Integrated Browser (`net_tls.pnk` + `studio_web.pnk`)**: Full X25519 + ChaCha20-Poly1305 + SHA-256 + DNS RFC 1035 stack written in pure `punk`. When Internet capability is enabled, factual questions automatically search live sources, display a Tool Execution Card in chat, open the article live in the right-hand browser panel, and ground the model response!
- **Real Project Workspace**:
  - **File Explorer**: Real Linux `SYS_getdents64` directory listing (`ml_readdir_flat`). Click folders to browse, click any file to open in the Editor.
  - **Code Editor**: Line-numbered DejaVu Sans Mono editor with live edits, `Guardar`, `Ejecutar` (compiles & runs `.pnk` in the Terminal), and `Al Chat`.
  - **Project Terminal**: Real non-blocking shell (`SYS_pipe` + `SYS_fork` + `SYS_execve`) streaming stdout/stderr live inside the IDE.
- **0.0% Idle CPU**: Event loop blocks cleanly on Linux `SYS_poll` (`ml_poll2`) watching X11 + `punkai2` pipes simultaneously, streaming tokens at 60 FPS without flicker.

## Pure `punk` Source Layout

- `punkai_studio.pnk` — Native X11 window (`AF_UNIX /tmp/.X11-unix/X0` + MIT-MAGIC-COOKIE-1), 3-pane dark UI, keyboard & mouse loop
- `studio_gfx.pnk` — Flat TrueColor `u32` framebuffer, anti-aliased rounded rects, Markdown renderer, 8-bit AA UTF-8 Spanish font engine (`STUDIOFONT.DAT`)
- `studio_web.pnk` + `net_tls.pnk` — Native TLS 1.3 HTTPS client, Wikipedia ES/EN search, clean HTML reader & link extractor
- `studio_agent.pnk` — Persistent warm `punkai2 --studio` daemon manager, live token streaming, workspace files, editor & terminal
- `punkai_gguf.pnk` + `gguf.pnk` + `bpe_gguf.pnk` — 50 KB AVX2/F16C/FMA GGUF v3 LLM inference engine (`--studio`, `-i`, and one-shot CLI)
- `STUDIOFONT.DAT` — 49 KB baked 8-bit alpha glyph atlas (Noto Sans Regular/Bold + DejaVu Sans Mono with full Spanish glyphs `áéíóúüñÁÉÍÓÚÜÑ¿¡`)

## Commands Inside Studio Chat

- Plain Spanish or English prompts (with live Internet TLS 1.3 auto-grounding when enabled)
- `/web <consulta>` — Force live TLS 1.3 search and open results in the Native Browser
- `https://...` — Fetch & read any webpage over native TLS 1.3
- `/ls` — Inspect and summarize files in the active project folder
- `/run <comando>` — Execute a shell command live in the Project Terminal
- `/reset` — Clear chat and reset KV-cache instantly
