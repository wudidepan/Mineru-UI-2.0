# MinerU All-in-One Console (MinerU 4.x Edition)

<div align="center">

[![MinerU](https://img.shields.io/badge/MinerU-4.x-orange.svg)](https://github.com/opendatalab/MinerU)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6.svg)

**English** | **[中文](README.md)**

An all-in-one Windows console for **MinerU 4.x** — integrating local VLM / GGUF inference, FastAPI server, Gradio WebUI, and one-click install, update, cleanup, and uninstall scripts.

Forked from [JTNE1221/Mineru-UI](https://github.com/JTNE1221/Mineru-UI) and fully adapted for **MinerU 4.x** (`mineru-kit` CLI), with a complete environment lifecycle toolkit.

</div>

---

## ✨ What's New Over Upstream (MinerU 4.x Highlights)

- 🔄 **Full MinerU 4.x CLI Adaptation**: Migrated to `mineru-kit parse` / `models download` / `api-server` / `webui`, with automatic migration of legacy MinerU 2.x settings in `mineru_gui_config.json`.
- 🧩 **Built-in `llama-cpp` VLM Engine by Default**: Avoids `No module named 'triton'` errors from `lmdeploy` on Windows; no separate `llama-server` startup required (while keeping the external GGUF tab optional).
- 📂 **Automatic Virtual Environment Discovery**: Automatically detects `.venv/`, `venv/`, the current folder, or the parent directory — no need to manually copy scripts into `.venv/`.
- 🛠️ **One-Click Lifecycle Toolkit**: Added [`mineru_toolkit.py`](mineru_toolkit.py) and four Windows batch entrypoints (Install / Update / Clean / Uninstall) with `uv` acceleration, Aliyun PyPI fallback, CUDA PyTorch installation (`cu132` / `cu126`) without CPU downgrade during updates, 3x download retries, and model verification.
- 🧹 **Base64 Image Cleanup Tip Included**: Provides ready-to-use regexes to strip oversized inline base64 images from parsed `.md` outputs.

---

## 📋 Prerequisites

| Requirement | Notes |
|-------------|-------|
| OS | Windows 10 / 11 |
| Python | 3.10+ (**3.12** recommended; check `Add python.exe to PATH` during setup) |
| GPU | NVIDIA GPU recommended (≥ 8 GB VRAM; CPU fallback works, though slower) |
| Optional | `uv` (faster venv & package installs); `pandoc` + `xelatex` (only needed for Markdown → Docx / PDF export) |

---

## 🚀 Quick Start

> **Note:** The GUI labels and `.bat` filenames/prompts are currently in Chinese, while every UI option, script, and CLI parameter is documented in English below. You can also run `python mineru_toolkit.py <install|update|clean|uninstall|status>` directly in English-friendly CLI form.

1. Double-click **`一键安装.bat`** (One-Click Install)
   - Automatically creates `.venv`, installs `mineru[torch]` + `customtkinter` + CUDA PyTorch, and downloads & verifies models (~1–2 GB packages + ~2 GB models on first run).
2. Double-click **`启动MinerU控制台.bat`** (Launch Console)
   - Choose mode `[1]` Global Shared (extracts global CUDA DLLs) or `[2]` Pure Isolated, then the GUI opens automatically.
3. In the right panel, choose an input file (`PDF` / image / `DOCX` / `PPTX` / `XLSX`) and output folder, then click **「▶ 开始解析」** (Start Parsing).

Parsed output is saved to `<output_dir>\<filename>.md` (with images embedded as base64 in a single self-contained Markdown file by default).

---

## 🧰 One-Click Scripts & CLI Toolkit

| Script | Purpose |
|--------|---------|
| `一键安装.bat` | Create `.venv`, install MinerU + `customtkinter`, install CUDA PyTorch, download & verify models |
| `一键更新.bat` | Upgrade `mineru` to the latest PyPI release and refresh models (keeps CUDA PyTorch intact) |
| `一键清理.bat` | Remove unused legacy models, ModelScope / HuggingFace download caches, logs, and temp files; add `--uv-cache` to also clear `uv` cache |
| `一键卸载.bat` | Remove `.venv`, models, GUI config, and caches; add `--keep-models` to preserve downloaded models |

All commands can also be invoked directly via `mineru_toolkit.py`:

```bat
python mineru_toolkit.py status
python mineru_toolkit.py update --dry-run
python mineru_toolkit.py update --prune
```

Supported CLI flags:

- `--dry-run`: Print planned commands/removals without modifying anything
- `-y` / `--yes`: Skip confirmation prompts
- `--source modelscope|huggingface|auto`: Select model download mirror (default: `modelscope`)
- `--tier basic|standard`: Select model tier to download/verify (default: `standard`, includes VLM)
- `--no-models`: Skip model download during `install`
- `--force`: Force package reinstall during `install`
- `--skip-software` / `--skip-models` / `--prune`: Skip package update, skip model refresh, or prune unused models during `update`
- `--uv-cache`: Also clear `uv` cache during `clean`
- `--keep-models`: Preserve `~/.mineru` models during `uninstall`

---

## 🧹 Tips: Strip Embedded Base64 Images via Regex (Shrink `.md` File Size)

By default, MinerU 4.x embeds extracted images directly into the output `.md` file as `data:image/...;base64,...` strings. While convenient for single-file sharing, image-heavy documents can produce huge `.md` files (tens of megabytes) that lag in editors or exceed LLM context limits.

If you only need text, equations, and tables, you can strip the embedded base64 strings in one pass using the regex patterns below (also saved locally in [`mineru识别图片正则式替换.txt`](mineru识别图片正则式替换.txt) for quick copy-paste):

- **Strip Markdown image syntax only** (`![...](data:image/...;base64,...)`):

```regex
!\[[^\]]*\]\(data:image\/[^;]+;base64,[^)]+\)
```

- **Strip both Markdown image syntax and HTML `src="..."` base64 data**:

```regex
(?:!\[[^\]]*\]\(|src\s*=\s*["'])(data:image\/[^;]+;base64,[A-Za-z0-9+/=]+)(?:\)|["'])
```

**How to apply (VS Code / Notepad++):**

1. Open the generated `.md` file in your editor
2. Press `Ctrl + H` to open Find & Replace
3. Enable **Regular Expression** mode (click the `.*` toggle)
4. Paste either regex above into **Find**, leave **Replace** empty
5. Click **Replace All**

---

## 📁 Project Structure

| File / Directory | Description |
|------------------|-------------|
| `一键安装.bat` / `一键更新.bat` / `一键清理.bat` / `一键卸载.bat` | Windows one-click batch entrypoints |
| `mineru_toolkit.py` | Standard-library-only environment manager (`status` / `install` / `update` / `clean` / `uninstall`) |
| `启动MinerU控制台.bat` | Console launcher (auto-locates `.venv`, toggles env mode, checks `customtkinter`) |
| `mineru_launcher.py` | Main GUI application |
| `mineru识别图片正则式替换.txt` | Quick-reference regex snippets for stripping base64 images from `.md` output |
| `README.md` / `README_EN.md` | Chinese and English documentation |
| `mineru_gui_config.json` | Auto-generated GUI settings (kept local, ignored by Git) |
| `.venv/` | Auto-created Python virtual environment (ignored by Git) |

Default model directory: `C:\Users\<YourUsername>\.mineru\models`

---

## 🖥️ Interface Overview

| Tab / Panel (UI Label) | Function |
|------------------------|----------|
| **GGUF 服务** (GGUF Server) | Optional external `llama-server` launcher (usually unnecessary since MinerU 4.x includes built-in `llama-cpp`) |
| **本地引擎** (Local Engine) | Configure model source, local model base directory, VLM engine, small-model backend, and model download/verify |
| **服务端** (Server) | Start/stop `mineru-kit api-server` (FastAPI) and `mineru-kit webui` (Gradio WebUI) |
| **右侧面板** (Right Panel) | Select input file/folder, output directory, parsing tier, OCR mode, post-processing, and run parsing |

- **Parsing Tier (`--tier`)**:
  - `flash` / `basic`: Small models only, fastest
  - `standard`: Small models + VLM, recommended default
  - `advanced`: Higher effort, slower
- **OCR Mode (`--ocr-mode`)**: `auto` / `txt` / `ocr`

---

## ⚙️ Environment Variables

MinerU 4.x reads `~/.mineru/config.yaml` or the following environment variables (set automatically by the GUI):

| Variable | Purpose |
|----------|---------|
| `MINERU_MODEL_SOURCE` | Model source: `auto` / `huggingface` / `modelscope` / `local` |
| `MINERU_MODEL_BASE_DIR` | Root directory containing models (default: `C:\Users\<YourUsername>\.mineru\models`) |
| `MINERU_MODEL_VLM_ENGINE` | VLM engine: `llama-cpp` / `lmdeploy` / `vllm` / `mlx` |
| `MINERU_MODEL_SMALL_BACKEND` | Small-model backend: `auto` / `torch` / `onnx` |

When Model Source is set to **`Local (读取下方模型目录)`**, point the model root directory to the parent folder containing `MinerU-4_models_torch`, `MinerU2.5-Pro-2605-1.2B-GGUF`, etc. Leaving it empty falls back to `auto`.

---

## 🩺 FAQ

**1. Parsing fails with `[WinError 2] The system cannot find the file specified`**

The launcher could not locate `mineru-kit` inside `.venv`. Both the batch launcher and `mineru_launcher.py` detect `.venv` automatically; if this still happens, run `一键安装.bat` first and check that `.venv\Scripts\mineru-kit.exe` exists.

**2. CLI error like `No such option: -p`**

That happens when legacy MinerU 2.x CLI flags are passed to MinerU 4.x. Launch via `启动MinerU控制台.bat` / `mineru_launcher.py` in this repository (adapted for `mineru-kit parse`).

**3. `No module named 'triton'`**

On Windows, `lmdeploy` requires `triton`, which is generally unavailable. The UI defaults to `llama-cpp`; you can also select `llama-cpp` manually under the **本地引擎** (Local Engine) tab.

**4. Slow or timed-out model downloads**

`一键安装.bat` / `一键更新.bat` automatically retry up to 3 times. If it still fails, switch mirrors via CLI:
`python mineru_toolkit.py update --source huggingface`.
Existing valid models are preserved if a download fails.

**5. Complete removal after uninstall**

`一键卸载.bat` removes `.venv`, models, config, and caches while leaving scripts intact. Delete the project folder itself afterward if you no longer need it (your parsed output files are stored elsewhere).

**6. Parsed `.md` files are huge and lag in text editors**

MinerU 4.x embeds images inline as base64 strings by default. See [🧹 Tips: Strip Embedded Base64 Images via Regex](#-tips-strip-embedded-base64-images-via-regex-shrink-md-file-size) above to strip them in one click.

---

## 📌 Tested Environment & Performance

- MinerU: 4.x (verified on `4.2.3`)
- PyTorch: CUDA build (`cu132` / `cu126` fallback)
- VLM Engine: `llama-cpp` (GGUF; 8 GB VRAM is sufficient)
- Speed: ~5–15 seconds per page once models are loaded

---

## 🙏 Credits & Attribution

- Upstream project: [JTNE1221/Mineru-UI](https://github.com/JTNE1221/Mineru-UI) (this repository is a fork adapted for MinerU 4.x with an integrated lifecycle toolkit; upstream README specifies MIT)
- Core parsing engine: [OpenDataLab/MinerU](https://github.com/opendatalab/MinerU)
