# MinerU 全功能控制台（MinerU 4.x 适配版）

<div align="center">

[![MinerU](https://img.shields.io/badge/MinerU-4.x-orange.svg)](https://github.com/opendatalab/MinerU)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6.svg)

**[English](README_EN.md)** | **中文**

一站式 MinerU 4.x 文档解析控制台：本地 VLM / GGUF 引擎、FastAPI 服务、Gradio WebUI，并提供一键安装、更新、清理与卸载脚本。

基于 [JTNE1221/Mineru-UI](https://github.com/JTNE1221/Mineru-UI) 二次开发，全面适配 **MinerU 4.x**（`mineru-kit` CLI），新增一键安装/更新/清理/卸载工具链。

</div>

---

## ✨ 相比原版的主要更新（MinerU 4.x 适配亮点）

- 🔄 **全面适配 MinerU 4.x 命令体系**：完整适配 `mineru-kit parse` / `models download` / `api-server` / `webui`，并支持将旧版 `mineru_gui_config.json`（MinerU 2.x 选项）自动迁移为 4.x 配置。
- 🧩 **默认内置 `llama-cpp` VLM 引擎**：规避 Windows 下 `lmdeploy` 缺少 `triton` 导致的启动报错，无需手动单独启动 `llama-server`（同时保留外挂 GGUF 服务选项卡）。
- 📂 **自动定位虚拟环境**：自动识别当前目录、`.venv/`、`venv/` 或上级目录，无需再手动将脚本复制到 `.venv/` 目录。
- 🛠️ **全新一键生命周期工具链**：新增 [`mineru_toolkit.py`](mineru_toolkit.py) 与四个一键 `.bat` 脚本（安装 / 更新 / 清理 / 卸载），支持 `uv` 加速、阿里云 PyPI 镜像回退、自动安装 CUDA 版 PyTorch（`cu132` / `cu126`）且更新时不降级为 CPU 版、模型下载自动重试（3 次）与完整性校验。
- 🧹 **附带 Markdown 内嵌图片清理方案**：提供正则替换表达式及操作说明，一键清除解析结果中体积庞大的 base64 图片编码。

---

## 📋 环境要求

| 依赖项 | 说明 |
|--------|------|
| 操作系统 | Windows 10 / 11 |
| Python | 3.10+（推荐 **3.12**，安装时请勾选 `Add python.exe to PATH`） |
| 显卡 | NVIDIA 显卡（推荐显存 ≥ 8 GB；无独显也可运行，速度会慢一些） |
| 可选工具 | `uv`（加速环境创建与包安装）；`pandoc` + `xelatex`（如需将解析后的 Markdown 转为 Docx / PDF） |

---

## 🚀 快速开始

1. 双击 **`一键安装.bat`**
   - 自动创建 `.venv` 虚拟环境、安装 `mineru[torch]` + `customtkinter` + CUDA 版 PyTorch，并从 ModelScope 下载与校验模型（首次约需 1–2 GB 软件依赖 + 约 2 GB 模型，取决于网速）。
2. 双击 **`启动MinerU控制台.bat`**
   - 按提示选择「全局共享」或「纯净隔离」虚拟环境模式后启动 GUI 控制台。
3. 在右侧面板选择输入文件（支持 PDF、图片、DOCX、PPTX、XLSX）和输出目录，点击 **「▶ 开始解析」**。

解析结果默认输出为 `<输出目录>\<文件名>.md`（图片以 base64 编码内嵌在单个 Markdown 文件中，方便直接分享）。

---

## 🧰 一键脚本与命令行工具

| 脚本 | 作用 |
|------|------|
| `一键安装.bat` | 创建 `.venv`、安装 MinerU + `customtkinter`、安装 CUDA 版 PyTorch、下载并校验模型 |
| `一键更新.bat` | 升级 MinerU 到 PyPI 最新版并刷新模型（不会把 CUDA 版 torch 降级成 CPU 版） |
| `一键清理.bat` | 删除未使用的旧模型、ModelScope / HuggingFace 下载缓存、日志及临时文件；加 `--uv-cache` 可同时清空 uv 缓存 |
| `一键卸载.bat` | 删除 `.venv`、模型、控制台配置和缓存；加 `--keep-models` 可保留模型 |

所有工具命令均支持以下常用参数，也可直接通过命令行运行 `mineru_toolkit.py`：

```bat
python mineru_toolkit.py status
python mineru_toolkit.py update --dry-run
python mineru_toolkit.py update --prune
```

常用参数说明：

- `--dry-run`：演练模式，只打印将要执行的命令或清理列表，不做实际修改
- `-y` / `--yes`：跳过交互确认
- `--source modelscope|huggingface|auto`：切换模型下载源（默认 `modelscope`）
- `--tier basic|standard`：指定下载/校验的模型档位（默认 `standard`，含 VLM）
- `--no-models`：安装时跳过模型下载（仅用于 `install`）
- `--force`：安装时强制重装软件包（仅用于 `install`）
- `--skip-software` / `--skip-models` / `--prune`：更新时跳过软件、跳过模型或清理未使用模型（仅用于 `update`）
- `--uv-cache`：清理时同时清空 `uv` 缓存（仅用于 `clean`）
- `--keep-models`：卸载时保留 `~/.mineru` 下的模型文件（仅用于 `uninstall`）

---

## 🧹 实用技巧：正则一键清除 Markdown 内嵌 base64 图片（大幅减小文件体积）

MinerU 4.x 默认将识别出的图片以 `data:image/...;base64,...` 的形式直接内嵌到输出的 `.md` 文件中。虽然单文件分享很方便，但如果文档图片较多，会导致单个 `.md` 文件体积暴增（动辄数十 MB），造成编辑器打开卡顿或无法直接喂给大模型处理。

如果你只需要纯文本 / 公式 / 表格内容，可使用下方正则表达式一键清除内嵌的 base64 图片数据（表达式也已保存在项目根目录的 [`mineru识别图片正则式替换.txt`](mineru识别图片正则式替换.txt) 中方便随时复制）：

- **仅清除标准 Markdown 内嵌图片语法**（`![...](data:image/...;base64,...)`）：

```regex
!\[[^\]]*\]\(data:image\/[^;]+;base64,[^)]+\)
```

- **同时兼容 Markdown 与 HTML `src="..."` 中的 base64 图片数据**：

```regex
(?:!\[[^\]]*\]\(|src\s*=\s*["'])(data:image\/[^;]+;base64,[A-Za-z0-9+/=]+)(?:\)|["'])
```

**操作步骤（以 VS Code / Notepad++ 为例）：**

1. 用编辑器打开解析生成的 `.md` 文件
2. 按 `Ctrl + H` 打开查找替换面板
3. 点击开启 **正则表达式模式**（`.*` 图标）
4. 在「查找」框粘贴上方任一条正则，「替换」框**保持留空**
5. 点击 **「全部替换」** 即可瞬间瘦身

---

## 📁 目录说明

| 文件 / 目录 | 说明 |
|-------------|------|
| `一键安装.bat` / `一键更新.bat` / `一键清理.bat` / `一键卸载.bat` | 四大生命周期管理的一键入口 |
| `mineru_toolkit.py` | 上述脚本的核心实现（含 `status` 环境体检命令，仅依赖标准库） |
| `启动MinerU控制台.bat` | GUI 启动器（自动定位虚拟环境、切换模式并检查 `customtkinter`） |
| `mineru_launcher.py` | GUI 控制台主程序 |
| `mineru识别图片正则式替换.txt` | 用于去除 `.md` 中 base64 图片数据的常用正则表达式备忘 |
| `README.md` / `README_EN.md` | 中英文项目说明文档 |
| `mineru_gui_config.json` | GUI 配置文件（首次运行后自动生成，本地保留，不纳入版本库） |
| `.venv/` | Python 虚拟环境目录（安装时自动创建，不纳入版本库） |

模型默认保存位置：`C:\Users\<用户名>\.mineru\models`

---

## 🖥️ 界面说明

| 选项卡 / 面板 | 功能 |
|---------------|------|
| **GGUF 服务** | 可选：外挂 `llama-server` 推理服务（MinerU 4.x 已内置 `llama-cpp` 引擎，一般无需单独启动） |
| **本地引擎** | 配置模型源、本地模型根目录、VLM 引擎、小模型后端，支持一键下载/校验模型 |
| **服务端** | 一键启停 `mineru-kit api-server`（FastAPI）和 `mineru-kit webui`（Gradio WebUI） |
| **右侧面板** | 选择输入文件/目录、输出目录、解析档位、OCR 模式、格式转换与图表分析开关，执行解析 |

- **解析档位（`--tier`）**：
  - `flash` / `basic`：只使用小模型，速度最快
  - `standard`：小模型 + VLM，日常推荐（默认）
  - `advanced`：更高计算投入（effort），耗时更长
- **OCR 模式（`--ocr-mode`）**：`auto` / `txt` / `ocr`

---

## ⚙️ 环境变量

MinerU 4.x 使用 `~/.mineru/config.yaml` 或以下环境变量，GUI 控制台会在执行任务时自动注入：

| 环境变量 | 作用 |
|----------|------|
| `MINERU_MODEL_SOURCE` | 模型来源：`auto` / `huggingface` / `modelscope` / `local` |
| `MINERU_MODEL_BASE_DIR` | 模型根目录（默认 `C:\Users\<用户名>\.mineru\models`） |
| `MINERU_MODEL_VLM_ENGINE` | VLM 引擎：`llama-cpp` / `lmdeploy` / `vllm` / `mlx` |
| `MINERU_MODEL_SMALL_BACKEND` | 小模型后端：`auto` / `torch` / `onnx` |

当「模型源 = `Local (读取下方模型目录)`」时，请把「模型根目录」指向包含 `MinerU-4_models_torch`、`MinerU2.5-Pro-2605-1.2B-GGUF` 等子目录的父目录；若留空或路径不存在，控制台会自动回退为 `auto`。

---

## 🩺 常见问题

**1. 解析报 `[WinError 2] 系统找不到指定的文件`**

启动器未找到虚拟环境中的 `mineru-kit`。本项目启动脚本与主程序已支持自动识别 `.venv`；若仍报错，请先运行 `一键安装.bat`，确认 `.venv\Scripts\mineru-kit.exe` 存在。

**2. 报 `No such option: -p` 之类的参数错误**

说明仍在以 MinerU 2.x 旧参数调用 4.x 环境。请使用本目录下的 `启动MinerU控制台.bat` / `mineru_launcher.py`（已全面适配 `mineru-kit parse`）。

**3. 报 `No module named 'triton'`**

Windows 上 `lmdeploy` 引擎依赖 `triton`，通常无法直接安装使用。界面默认已自动切换到 `llama-cpp`，也可在「本地引擎」选项卡中手动选择 `llama-cpp`。

**4. 下载模型很慢或超时**

`一键安装.bat` / `一键更新.bat` 遇到网络波动会自动重试 3 次；如仍失败可换源下载：
`python mineru_toolkit.py update --source huggingface`。
已有本地模型不会因下载失败而丢失，校验通过即可继续使用。

**5. 卸载后想彻底删除**

`一键卸载.bat` 会清理虚拟环境、模型、配置和缓存，但保留当前目录中的脚本；不需要时直接删除整个项目文件夹即可（解析输出的结果文件不在项目目录中）。

**6. 解析出来的 `.md` 文件体积特别大、编辑器打开很卡**

这是由于图片以 base64 格式直接内嵌进了 `.md` 文件。若只需文本与公式，请参考上文 [🧹 实用技巧：正则一键清除 Markdown 内嵌 base64 图片](#-实用技巧正则一键清除-markdown-内嵌-base64-图片大幅减小文件体积) 进行一键清理。

---

## 📌 参考版本与性能

- MinerU：4.x（验证版本 `4.2.3`）
- PyTorch：CUDA 版（`cu132` / `cu126` 自动回退）
- VLM 引擎：`llama-cpp`（GGUF，8 GB 显存即可流畅运行，实测占用在 4 GB ）
- 解析耗时参考：模型已加载时单页约 5–15 秒

---

## 🙏 致谢与声明

- 上游项目：[JTNE1221/Mineru-UI](https://github.com/JTNE1221/Mineru-UI)（本仓库为其 Fork，在其基础上完成了 MinerU 4.x 全面适配与环境管理工具链增强；原仓库 README 声明采用 MIT 协议）
- 核心引擎：[OpenDataLab/MinerU](https://github.com/opendatalab/MinerU)
