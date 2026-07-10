# MinerU Portable Launcher (GGUF / VLM / API / Gradio)

<div align="center">

[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)

**English** | **[中文](README.md)**

A one-stop portable launcher for MinerU — supporting GGUF quantized models, local VLM engines, FastAPI services, and Gradio WebUI.
Official Project Documentation: https://opendatalab.github.io/MinerU/en/

</div>

---

## ✨ Features

- 🚀 **One-Click Install** — Automatically creates a virtual environment, with Alibaba mirror support for faster downloads in China
- 🧩 **GGUF Support** — Integrates llama.cpp server for low-VRAM inference
- 🔧 **Multi-Engine** — Switch between `hybrid-engine`, `vlm-engine`, and `pipeline` backends
- 🌐 **Server Mode** — Launch MinerU FastAPI and Gradio WebUI with one click
- 💾 **Persistent Config** — All UI settings are auto-saved and restored on next launch
- 🛡️ **Environment Isolation** — Choose between "Global Shared" and "Pure Isolated" venv modes

---

## 📋 Prerequisites

| Dependency | Notes |
|------------|-------|
| Python 3.10+ | Recommended: 3.10 ~ 3.12 |
| NVIDIA GPU | Recommended VRAM ≥ 8GB (GGUF mode works with as low as 4GB) |
| CUDA Toolkit | 11.8 or 12.x |
| Git | For cloning this repository |

---

## 🚀 Quick Start

### Step 1: Install MinerU

Double-click `install_mineru_en.bat` (or `install_mineru.bat` for China mainland users with Alibaba mirror).

The script will automatically:
- Create a `.venv` virtual environment in the current directory
- Install MinerU and all dependencies (Alibaba mirror is used automatically for China users)

### Step 2: Download GGUF Model or Official Model (Official models can be auto-downloaded when running MinerU)

If you plan to use GGUF quantized mode (recommended for low VRAM):

1. Download the GGUF model: [MinerU2.5-Pro-2605-1.2B-GGUF](https://huggingface.co/mradermacher/MinerU2.5-Pro-2605-1.2B-GGUF)
2. Download the latest `llama.cpp` release: [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases)
3. Place `llama-server.exe` (or the equivalent binary for your platform) into the `.venv/bin/` directory

Official Model:
https://huggingface.co/opendatalab/MinerU2.5-Pro-2605-1.2B
It can be placed in any location, but you need to modify the configuration in `C:\Users\<YourUsername>\mineru.json`

### Step 3: Launch the Console

Copy the following files into the `.venv/` directory:

| Language | Files to Copy |
|----------|--------------|
| English | `Start MinerU Console.bat` + `mineru_launcher_en.py` |
| Chinese | `启动MinerU控制台.bat` + `mineru_launcher.py` |

Double-click the corresponding `.bat` file to launch the GUI console.

---

## 🖥️ Interface Overview

The launcher provides a three-column interface:

| Tab | Description |
|-----|-------------|
| **GGUF Server** | Configure and launch llama.cpp inference server |
| **Local Engine** | Configure VLM / Hybrid local inference engine |
| **Server** | Launch FastAPI / Gradio remote services |
| **Right Panel** | Set parsing parameters and execute document parsing tasks |

---

## ⚙️ Configuration

MinerU's underlying configuration file is located at: `C:\Users\<YourUsername>\mineru.json`

If model path settings from the GUI don't take effect, you can manually edit this file:

```json
{
    "model-source": "local",
    "models-dir": {
        "vlm": "D:\\models\\MinerU2.5-Pro-2605-1.2B",
        "pipeline": "D:\\models\\PDF-Extract-Kit-1_0"
    }
}