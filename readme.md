# MinerU Portable Launcher (支持 GGUF / VLM / API / Gradio)

<div align="center">

[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)

**[English](README_EN.md)** | **中文**

一站式 MinerU 便携启动器，支持 GGUF 量化模型、本地 VLM 引擎、FastAPI 服务和 Gradio WebUI。

</div>

---

## ✨ 功能特性

- 🚀 **一键安装**：自动创建虚拟环境，支持国内阿里镜像加速
- 🧩 **GGUF 支持**：集成 llama.cpp 服务端，低显存即可运行
- 🔧 **多引擎切换**：支持 `hybrid-engine` / `vlm-engine` / `pipeline` 后端
- 🌐 **服务端模式**：一键启动 MinerU FastAPI 和 Gradio WebUI
- 💾 **配置持久化**：所有 UI 设置自动保存，下次启动无需重复配置
- 🛡️ **环境隔离**：支持「全局共享」与「纯净隔离」两种虚拟环境模式

---

## 📋 前置要求

| 依赖项 | 说明 |
|--------|------|
| Python 3.10+ | 推荐 3.10 ~ 3.12 |
| NVIDIA GPU | 推荐显存 ≥ 8GB（GGUF 模式可低至 4GB） |
| CUDA Toolkit | 11.8 或 12.x |
| Git | 用于克隆仓库 |

---

## 🚀 快速开始

### 第一步：安装 MinerU

双击运行 `install_mineru.bat`（国内用户推荐）或 `install_mineru_en.bat`。

脚本会自动：
- 在当前目录创建 `.venv` 虚拟环境
- 安装 MinerU 及所有依赖（国内用户自动使用阿里镜像源）

### 第二步：下载 GGUF 模型 或 官方模型（官方模型运行Mineru可自动下载）

如果你打算使用 GGUF 量化模式（低显存推荐）：

1. 下载 GGUF 模型：[MinerU2.5-Pro-2605-1.2B-GGUF](https://huggingface.co/mradermacher/MinerU2.5-Pro-2605-1.2B-GGUF)
2. 下载 `llama.cpp` 最新 Release：[llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases)
3. 将 `llama-server.exe`（或对应平台的可执行文件）放入 `.venv/bin/` 目录

官方模型：
https://huggingface.co/opendatalab/MinerU2.5-Pro-2605-1.2B
放在任意位置需要在C:\Users你的用户名>\mineru.json配置中修改


### 第三步：启动控制台

将以下文件复制到 `.venv/` 目录中：

| 语言版本 | 需要复制的文件 |
|----------|---------------|
| 中文版 | `启动MinerU控制台.bat` + `mineru_launcher.py` |
| 英文版 | `Start MinerU Console.bat` + `mineru_launcher_en.py` |

双击对应的 `.bat` 文件即可启动 GUI 控制台。

---

## 🖥️ 界面预览

启动后你会看到三栏式界面：

| 选项卡 | 功能 |
|--------|------|
| **GGUF 服务** | 配置并启动 llama.cpp 推理服务 |
| **本地引擎** | 配置 VLM / Hybrid 本地推理引擎 |
| **服务端** | 启动 FastAPI / Gradio 远程服务 |
| **右侧面板** | 设置解析参数并执行文档解析任务 |

---

## ⚙️ 配置说明

MinerU 的底层配置文件位于：C:\Users你的用户名>\mineru.json


如果 GUI 中的模型路径设置未生效，可以手动编辑该文件：

```json
{
    "model-source": "local",
    "models-dir": {
        "vlm": "D:\\models\\MinerU2.5-Pro-2605-1.2B",
        "pipeline": "D:\\models\\PDF-Extract-Kit-1_0"
    }
}