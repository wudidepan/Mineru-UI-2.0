import customtkinter as ctk
from tkinter import filedialog
import subprocess
import threading
import os
import json
import glob
import shutil

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

# ---------------------------------------------------------------------------
# 环境定位：MinerU 4.x 的 CLI 是 mineru-kit，必须用虚拟环境里的解释器/脚本运行
# ---------------------------------------------------------------------------
APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(APP_DIR, "mineru_gui_config.json")


def _find_venv_dir():
    """定位虚拟环境根目录，兼容三种布局。"""
    candidates = [
        APP_DIR,                                  # bat/脚本被复制进 venv 根目录
        os.path.join(APP_DIR, ".venv"),
        os.path.join(APP_DIR, "venv"),
        os.path.dirname(APP_DIR),                 # 脚本位于 <venv>/Scripts 之类子目录
    ]
    for cand in candidates:
        if os.path.isfile(os.path.join(cand, "Scripts", "python.exe")):
            return os.path.abspath(cand)
    return ""


def _find_venv_scripts():
    if VENV_DIR:
        return os.path.join(VENV_DIR, "Scripts")
    return ""


def cli_tool(name):
    """返回虚拟环境内的可执行文件全路径；找不到时回退到 PATH 中的名字。"""
    if VENV_SCRIPTS:
        exe = os.path.join(VENV_SCRIPTS, name + ".exe")
        if os.path.isfile(exe):
            return exe
    return shutil.which(name) or name


VENV_DIR = _find_venv_dir()
VENV_SCRIPTS = _find_venv_scripts()

TIERS = ["flash", "basic", "standard", "advanced"]
TIER_ALIASES = {"medium": "basic", "high": "standard", "low": "flash", "best": "advanced"}

SOURCE_LOCAL = "Local (读取下方模型目录)"
SOURCE_CHOICES = [SOURCE_LOCAL, "ModelScope", "HuggingFace", "Auto"]
SOURCE_MAP = {
    SOURCE_LOCAL: "local",
    "Local (仅读取下方指定的本地目录)": "local",   # 旧配置兼容
    "ModelScope": "modelscope",
    "HuggingFace": "huggingface",
    "Auto": "auto",
}

ENGINE_CHOICES = ["llama-cpp", "auto", "lmdeploy", "vllm"]
SMALL_BACKEND_CHOICES = ["auto", "torch", "onnx"]


def has_module(name):
    """当前解释器是否可导入某个模块（用于判断 VLM 引擎可用性）。"""
    try:
        import importlib.util
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False

MODEL_REPOS = (
    "MinerU-4_models_torch",
    "MinerU-4_models_onnx",
    "MinerU2.5-Pro-2605-1.2B",
    "MinerU2.5-Pro-2605-1.2B-GGUF",
)


class MinerULauncher(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("MinerU 全功能控制台 v8.1 (MinerU 4.x / API / Gradio)")
        self.geometry("1200x950")
        self.minsize(1100, 800)

        # 进程管理
        self.llama_process = None
        self.mineru_process = None
        self.api_process = None
        self.gradio_process = None
        self.download_process = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)

        # 左侧选项卡：GGUF / 本地引擎 / 服务端
        self.tab_view = ctk.CTkTabview(self)
        self.tab_view.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        self.tab_view.add("GGUF 服务")
        self.tab_view.add("本地引擎")
        self.tab_view.add("服务端")
        self.tab_view.set("本地引擎")

        # 右侧解析任务面板（可滚动）
        self.right_scroll = ctk.CTkScrollableFrame(self, label_text="解析任务")
        self.right_scroll.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")

        # 配置项注册表（包含所有需要持久化的控件名）
        self.config_keys = [
            "llama_path", "model_path", "mmproj_path", "port", "ctx_size", "gpu_layers", "batch_size",
            "use_fa", "model_source", "model_name", "offline_mode",
            "engine_type", "small_backend", "extra_args", "cuda_visible",
            "input_path", "output_path", "effort", "method", "output_format",
            "enable_convert", "enable_img_analysis",
            # 服务端配置
            "api_host", "api_port", "api_enable_preload",
            "gradio_server_name", "gradio_server_port", "gradio_api_url",
            "gradio_enable_example", "gradio_enable_api",
        ]

        self.build_gguf_tab()
        self.build_local_engine_tab()
        self.build_server_tab()
        self.build_right_panel()
        self.create_log_frame()

        self.tab_view.configure(command=self.on_tab_changed)
        self.load_config()
        self.normalize_loaded_config()
        self.log_environment()

    # ---------- 环境信息 ----------
    def log_environment(self):
        if VENV_DIR:
            self.log(f"MinerU 虚拟环境: {VENV_DIR}")
        else:
            self.log("[!] 未找到虚拟环境，将依赖系统 PATH 中的 mineru-kit。")
            self.log("    建议把 启动MinerU控制台.bat 与 mineru_launcher.py 放在 .venv 同级或 .venv 内。")
        tool = cli_tool("mineru-kit")
        if os.path.isfile(tool):
            self.log(f"MinerU 命令行: {tool}")
        else:
            self.log(f"[!] 未找到 mineru-kit（{tool}），请先运行 一键安装.bat 安装 MinerU 4.x。")

    def on_tab_changed(self):
        current = self.tab_view.get()
        if current == "GGUF 服务":
            backend = "远程 VLM (llama-server)"
        elif current == "本地引擎":
            backend = f"tier={self.resolve_tier()}"
        else:
            backend = "N/A (服务端模式)"
        self.backend_label.configure(text=backend)

    # ---------- 日志 ----------
    def create_log_frame(self):
        frame = ctk.CTkFrame(self)
        frame.grid(row=1, column=0, columnspan=2, padx=10, pady=10, sticky="nsew")
        self.log_box = ctk.CTkTextbox(frame, height=180)
        self.log_box.pack(fill="both", expand=True, padx=5, pady=5)
        self.log("系统就绪。支持本地解析、API 服务和 WebUI。")

    def log(self, message):
        try:
            self.log_box.insert("end", message + "\n")
            self.log_box.see("end")
        except Exception:
            safe = message.encode("ascii", errors="replace").decode("ascii")
            self.log_box.insert("end", safe + "\n")
            self.log_box.see("end")

    # ---------- GGUF 选项卡 ----------
    def build_gguf_tab(self):
        scroll = ctk.CTkScrollableFrame(self.tab_view.tab("GGUF 服务"))
        scroll.pack(fill="both", expand=True, padx=5, pady=5)

        ctk.CTkLabel(scroll, text="GGUF 服务端配置 (llama-server)",
                     font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)

        self.llama_path = self.add_file_picker(scroll, "llama-server 路径:", "选择")
        self.model_path = self.add_file_picker(scroll, "主模型 (.gguf):", "选择")
        self.mmproj_path = self.add_file_picker(scroll, "视觉模块 (mmproj.gguf):", "选择")

        self.port = self.add_entry(scroll, "服务端口 (--port):", "30000")
        self.ctx_size = self.add_entry(scroll, "上下文窗口 (-c):", "8192")
        self.gpu_layers = self.add_entry(scroll, "GPU 卸载层数 (-ngl):", "99")
        self.batch_size = self.add_entry(scroll, "批处理大小 (-b):", "512")

        self.use_fa = ctk.CTkCheckBox(scroll, text="启用 Flash Attention (-fa)")
        self.use_fa.pack(pady=5, anchor="w", padx=20)
        self.use_fa.select()

        ctk.CTkLabel(scroll, text="说明：MinerU 4.x 已内置 llama-cpp 引擎，"
                                  "本地引擎选项卡选择 llama-cpp 即可，无需单独起 llama-server。",
                     justify="left", text_color="gray", wraplength=430).pack(anchor="w", padx=20, pady=(10, 0))

        btn_frame = ctk.CTkFrame(scroll, fg_color="transparent")
        btn_frame.pack(pady=15)
        ctk.CTkButton(btn_frame, text="▶ 启动 GGUF 服务", command=self.start_gguf,
                      fg_color="darkred").pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="⏹ 关闭", command=self.stop_gguf,
                      fg_color="gray", width=60).pack(side="right", padx=5)

    # ---------- 本地引擎选项卡 ----------
    def build_local_engine_tab(self):
        scroll = ctk.CTkScrollableFrame(self.tab_view.tab("本地引擎"))
        scroll.pack(fill="both", expand=True, padx=5, pady=5)

        ctk.CTkLabel(scroll, text="本地引擎配置 (MinerU 4.x: 解析档位 + 本地 VLM)",
                     font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)

        ctk.CTkLabel(scroll, text="模型源策略", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(10, 0))
        self.model_source = self.add_option_menu(scroll, "", SOURCE_CHOICES)
        self.model_source.set(SOURCE_LOCAL)

        self.model_name = self.add_file_picker(scroll, "模型根目录 (可选，含 MinerU-4_models_torch 等子目录):",
                                               "选择", is_dir=True)

        self.offline_mode = ctk.CTkCheckBox(scroll, text="强制离线 (HF_HUB_OFFLINE=1)")
        self.offline_mode.pack(anchor="w", padx=20, pady=5)

        btn_frame = ctk.CTkFrame(scroll, fg_color="transparent")
        btn_frame.pack(pady=8)
        ctk.CTkButton(btn_frame, text="⬇ 下载/校验运行模型", command=self.download_models,
                      fg_color="#2b6cb0").pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="⏹ 停止下载", command=self.stop_download,
                      fg_color="gray", width=80).pack(side="left", padx=5)

        ctk.CTkLabel(scroll, text="推理引擎与后端", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(15, 0))
        self.engine_type = self.add_option_menu(scroll, "VLM 引擎 (model.vlm.engine):", ENGINE_CHOICES)
        self.engine_type.set("llama-cpp")
        self.small_backend = self.add_option_menu(scroll, "小模型后端 (model.small_backend):",
                                                  SMALL_BACKEND_CHOICES)
        self.small_backend.set("auto")

        ctk.CTkLabel(scroll, text="其他参数", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(15, 0))
        self.cuda_visible = self.add_entry(scroll, "CUDA_VISIBLE_DEVICES:", "0")
        self.extra_args = self.add_entry(scroll, "附加命令行参数 (4.x 语法):", "")

        ctk.CTkLabel(scroll, text="提示：max-model-len / gpu-memory-utilization / enforce-eager "
                                  "属于 MinerU 2.x 的引擎参数，4.x 已内置管理，无需再填。",
                     justify="left", text_color="gray", wraplength=430).pack(anchor="w", padx=20, pady=(10, 0))

    # ---------- 服务端选项卡 ----------
    def build_server_tab(self):
        tab = self.tab_view.tab("服务端")
        scroll = ctk.CTkScrollableFrame(tab, label_text="服务管理")
        scroll.pack(fill="both", expand=True, padx=5, pady=5)

        # ---- mineru-kit api-server ----
        api_frame = ctk.CTkFrame(scroll)
        api_frame.pack(fill="x", padx=10, pady=10)
        ctk.CTkLabel(api_frame, text="MinerU FastAPI 服务 (mineru-kit api-server)",
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=10, pady=(10, 0))

        self.api_host = self.add_entry(api_frame, "监听地址 (--host):", "127.0.0.1")
        self.api_port = self.add_entry(api_frame, "端口 (--port):", "8000")
        self.api_enable_preload = ctk.CTkCheckBox(api_frame, text="启动时预加载模型 (--preload-models)")
        self.api_enable_preload.pack(anchor="w", padx=20, pady=5)

        api_btn_frame = ctk.CTkFrame(api_frame, fg_color="transparent")
        api_btn_frame.pack(pady=5)
        ctk.CTkButton(api_btn_frame, text="▶ 启动 API 服务", command=self.start_api,
                      fg_color="darkgreen").pack(side="left", padx=5)
        ctk.CTkButton(api_btn_frame, text="⏹ 停止 API", command=self.stop_api,
                      fg_color="gray", width=70).pack(side="left", padx=5)

        api_info = ("提示：启动后访问 http://127.0.0.1:8000/docs 查看 API 文档。\n"
                    "• 健康检查: GET /health\n"
                    "• 异步解析: POST /tasks\n"
                    "• 同步解析: POST /file_parse\n"
                    "• 任务查询: GET /tasks/{task_id}")
        ctk.CTkLabel(api_frame, text=api_info, justify="left", text_color="gray").pack(anchor="w", padx=20, pady=(0, 10))

        # ---- mineru-kit webui ----
        gradio_frame = ctk.CTkFrame(scroll)
        gradio_frame.pack(fill="x", padx=10, pady=10)
        ctk.CTkLabel(gradio_frame, text="Gradio WebUI (mineru-kit webui)",
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=10, pady=(10, 0))

        self.gradio_server_name = self.add_entry(gradio_frame, "服务器名称 (--server-name):", "127.0.0.1")
        self.gradio_server_port = self.add_entry(gradio_frame, "端口 (--server-port):", "7860")
        self.gradio_api_url = self.add_entry(gradio_frame, "API 地址 (--api-url, 留空自动拉起):", "")

        chk_frame = ctk.CTkFrame(gradio_frame, fg_color="transparent")
        chk_frame.pack(fill="x", padx=20, pady=5)
        self.gradio_enable_example = ctk.CTkCheckBox(chk_frame, text="启用示例文件")
        self.gradio_enable_example.pack(side="left", padx=5)
        self.gradio_enable_api = ctk.CTkCheckBox(chk_frame, text="启用 Gradio API")
        self.gradio_enable_api.pack(side="left", padx=5)

        gradio_btn_frame = ctk.CTkFrame(gradio_frame, fg_color="transparent")
        gradio_btn_frame.pack(pady=5)
        ctk.CTkButton(gradio_btn_frame, text="▶ 启动 Gradio", command=self.start_gradio,
                      fg_color="darkgreen").pack(side="left", padx=5)
        ctk.CTkButton(gradio_btn_frame, text="⏹ 停止 Gradio", command=self.stop_gradio,
                      fg_color="gray", width=70).pack(side="left", padx=5)

        gradio_info = ("浏览器访问 http://127.0.0.1:7860 使用 WebUI。\n"
                       "• 若不指定 API 地址，Gradio 会自动拉起本地解析服务。\n"
                       "• 可上传 PDF、图片、DOCX、PPTX、XLSX 文件进行解析。")
        ctk.CTkLabel(gradio_frame, text=gradio_info, justify="left", text_color="gray").pack(anchor="w", padx=20, pady=(0, 10))

    # ---------- 右侧解析任务面板 ----------
    def build_right_panel(self):
        frame = self.right_scroll
        ctk.CTkLabel(frame, text="MinerU 解析任务", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)

        self.input_path = self.add_file_picker(frame, "输入文件/目录 (位置参数):", "选择", is_mineru_input=True)
        self.output_path = self.add_file_picker(frame, "输出目录 (-o):", "选择", is_dir=True)

        ctk.CTkLabel(frame, text="当前后端:").pack(anchor="w", padx=20, pady=(5, 0))
        self.backend_label = ctk.CTkLabel(frame, text="tier=standard", font=ctk.CTkFont(weight="bold"))
        self.backend_label.pack(anchor="w", padx=20, pady=2)

        self.effort = self.add_option_menu(frame, "解析档位 (--tier):", TIERS)
        self.effort.set("standard")
        self.method = self.add_option_menu(frame, "解析方法 (--ocr-mode):", ["auto", "txt", "ocr"])
        self.output_format = self.add_option_menu(frame, "输出格式:", ["Markdown", "Docx", "PDF"])
        self.effort.configure(command=lambda _: self.on_tab_changed())

        ctk.CTkLabel(frame, text="提示：文档语言、公式与表格由 MinerU 4.x 自动识别，无需单独开关。",
                     justify="left", text_color="gray", wraplength=480).pack(anchor="w", padx=20, pady=(6, 0))

        self.enable_convert = ctk.CTkCheckBox(frame, text="启用 Pandoc 后处理转换")
        self.enable_convert.pack(pady=2, anchor="w", padx=20)
        self.enable_convert.select()

        self.enable_img_analysis = ctk.CTkCheckBox(frame, text="图表分析 (--image-analysis)")
        self.enable_img_analysis.pack(pady=2, anchor="w", padx=20)
        self.enable_img_analysis.select()

        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.pack(pady=15)
        ctk.CTkButton(btn_frame, text="▶ 开始解析", command=self.start_mineru,
                      fg_color="darkgreen").pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="⏹ 终止", command=self.stop_mineru,
                      fg_color="gray", width=60).pack(side="right", padx=5)

    # ---------- 控件工厂 ----------
    def add_file_picker(self, parent, label_text, btn_text, is_dir=False, is_mineru_input=False):
        lbl = ctk.CTkLabel(parent, text=label_text)
        lbl.pack(anchor="w", padx=20, pady=(5, 0))
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=2)
        entry = ctk.CTkEntry(row)
        entry.pack(side="left", fill="x", expand=True, padx=(0, 5))

        def pick():
            path = filedialog.askdirectory() if is_dir else filedialog.askopenfilename(
                filetypes=[("支持的文件", "*.pdf;*.docx;*.pptx;*.xlsx;*.png;*.jpg;*.jpeg")] if is_mineru_input else [("所有文件", "*.*")])
            if path:
                entry.delete(0, 'end')
                entry.insert(0, path)

        ctk.CTkButton(row, text=btn_text, width=60, command=pick).pack(side="right")
        return entry

    def add_entry(self, parent, label_text, default_val):
        """创建带标签的输入框（无按钮）"""
        lbl = ctk.CTkLabel(parent, text=label_text)
        lbl.pack(anchor="w", padx=20, pady=(5, 0))
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=2)
        entry = ctk.CTkEntry(row)
        entry.pack(side="left", fill="x", expand=True)
        entry.insert(0, default_val)
        return entry

    def add_option_menu(self, parent, label_text, options):
        if label_text:
            lbl = ctk.CTkLabel(parent, text=label_text)
            lbl.pack(anchor="w", padx=20, pady=(5, 0))
        opt = ctk.CTkOptionMenu(parent, values=options)
        opt.pack(fill="x", padx=20, pady=2)
        return opt

    # ---------- 配置持久化 ----------
    def save_config(self):
        config = {"active_tab": self.tab_view.get()}
        for key in self.config_keys:
            widget = getattr(self, key)
            config[key] = widget.get()
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
        except Exception as e:
            self.log(f"[-] 保存配置失败: {e}")

    def load_config(self):
        if not os.path.exists(CONFIG_FILE):
            return
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
            self.tab_view.set(config.get("active_tab", "本地引擎"))
            for key in self.config_keys:
                if key in config:
                    widget = getattr(self, key)
                    val = config[key]
                    if isinstance(widget, ctk.CTkCheckBox):
                        widget.select() if val else widget.deselect()
                    elif isinstance(widget, ctk.CTkOptionMenu):
                        widget.set(val)
                    else:
                        widget.delete(0, 'end')
                        widget.insert(0, str(val))
        except Exception as e:
            self.log(f"[-] 配置加载失败: {e}")

    def normalize_loaded_config(self):
        """旧版配置（MinerU 2.x 语义）向 4.x 取值迁移。"""
        source = self.model_source.get()
        if source not in SOURCE_CHOICES:
            self.model_source.set(SOURCE_LOCAL if "Local" in source else "Auto")

        tier = self.effort.get().strip().lower()
        tier = TIER_ALIASES.get(tier, tier)
        self.effort.set(tier if tier in TIERS else "standard")

        if self.engine_type.get() not in ENGINE_CHOICES:
            self.engine_type.set("llama-cpp")
        if self.engine_type.get() == "lmdeploy" and not has_module("triton"):
            self.engine_type.set("llama-cpp")
            self.log("[i] 当前环境缺少 triton，lmdeploy 引擎无法启动，VLM 引擎已切换为 llama-cpp。")
        if self.small_backend.get() not in SMALL_BACKEND_CHOICES:
            self.small_backend.set("auto")

    def resolve_tier(self):
        value = (self.effort.get() or "").strip().lower()
        tier = TIER_ALIASES.get(value, value)
        return tier if tier in TIERS else "standard"

    # ---------- 环境变量 ----------
    def build_env(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        if VENV_SCRIPTS:
            env["PATH"] = VENV_SCRIPTS + os.pathsep + env.get("PATH", "")
            env["VIRTUAL_ENV"] = VENV_DIR
        return env

    def apply_model_env(self, env):
        """把界面上的模型选项翻译成 MinerU 4.x 的 MINERU_MODEL_* 环境变量。"""
        selected = SOURCE_MAP.get(self.model_source.get().strip(), "auto")
        base_dir = self.model_name.get().strip()

        if selected == "local":
            if base_dir and os.path.isdir(base_dir):
                base_dir = os.path.abspath(os.path.expanduser(base_dir))
                # 用户可能直接选了某个仓库子目录，自动上移一层
                if os.path.basename(base_dir) in MODEL_REPOS:
                    base_dir = os.path.dirname(base_dir)
                env["MINERU_MODEL_BASE_DIR"] = base_dir
                env["MINERU_MODEL_SOURCE"] = "local"
                if not any(os.path.isdir(os.path.join(base_dir, name)) for name in MODEL_REPOS):
                    self.log(f"[!] {base_dir} 下没有发现 {', '.join(MODEL_REPOS[:2])} 等子目录，Local 模式可能找不到模型。")
            else:
                env["MINERU_MODEL_SOURCE"] = "auto"
                self.log("[!] 模型源为 Local，但模型根目录为空/不存在，本次自动回退为 auto。")
        else:
            env["MINERU_MODEL_SOURCE"] = selected

        engine = self.engine_type.get().strip()
        if engine and engine != "auto":
            env["MINERU_MODEL_VLM_ENGINE"] = engine
        backend = self.small_backend.get().strip()
        if backend and backend != "auto":
            env["MINERU_MODEL_SMALL_BACKEND"] = backend

        if self.offline_mode.get():
            env["HF_HUB_OFFLINE"] = "1"
            env["TRANSFORMERS_OFFLINE"] = "1"
            self.log("[🛡️] 离线模式已激活。")
        return env

    # ---------- 模型下载 ----------
    def download_models(self):
        self.save_config()
        if self.download_process and self.download_process.poll() is None:
            self.log("[-] 模型下载已在进行中。")
            return
        tier = self.resolve_tier()
        if tier not in ("basic", "standard"):
            self.log(f"[i] 档位 {tier} 复用 standard 档模型，按 standard 下载。")
            tier = "standard"

        env = self.apply_model_env(self.build_env())
        source = env.get("MINERU_MODEL_SOURCE", "auto")
        if source == "local":
            source = "auto"

        cmd = [cli_tool("mineru-kit"), "models", "download", "--tier", tier, "--source", source]
        engine = env.get("MINERU_MODEL_VLM_ENGINE")
        if tier == "standard" and engine:
            cmd += ["--vlm-engine", engine]
        self.log(f"\n[+] 下载模型 (tier={tier}, source={source}): {' '.join(cmd)}")

        def run():
            try:
                self.download_process = subprocess.Popen(
                    cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding='utf-8', errors='replace')
                for line in self.download_process.stdout:
                    line = line.strip()
                    if line:
                        self.log(line)
                ret = self.download_process.wait()
                self.log("[+] 模型已就绪。" if ret == 0 else f"[-] 模型下载失败，返回码: {ret}")
            except Exception as e:
                self.log(f"[!] 模型下载异常: {e}")
            finally:
                self.download_process = None

        threading.Thread(target=run, daemon=True).start()

    def stop_download(self):
        if self.download_process and self.download_process.poll() is None:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.download_process.pid)],
                           capture_output=True)
            self.download_process = None
            self.log("[!] 模型下载已终止。")
        else:
            self.log("[-] 没有正在进行的模型下载。")

    # ---------- 服务进程管理 ----------
    def start_api(self):
        self.save_config()
        if self.api_process and self.api_process.poll() is None:
            self.log("[-] API 服务已在运行。")
            return
        env = self.build_env()
        cmd = [cli_tool("mineru-kit"), "api-server",
               "--host", self.api_host.get(),
               "--port", self.api_port.get()]
        if self.api_enable_preload.get():
            cmd.append("--preload-models")
        self.log(f"[+] 启动 API 服务: {' '.join(cmd)}")

        def run():
            try:
                self.api_process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                    text=True, encoding='utf-8', errors='replace')
                for line in self.api_process.stdout:
                    self.log(line.strip())
                self.log("[*] API 服务已停止。")
            except Exception as e:
                self.log(f"[!] API 服务异常: {e}")
                self.api_process = None

        threading.Thread(target=run, daemon=True).start()

    def stop_api(self):
        if self.api_process and self.api_process.poll() is None:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.api_process.pid)], capture_output=True)
            self.api_process = None
            self.log("[!] API 服务已终止。")
        else:
            self.log("[-] API 服务未在运行。")

    def start_gradio(self):
        self.save_config()
        if self.gradio_process and self.gradio_process.poll() is None:
            self.log("[-] Gradio 服务已在运行。")
            return
        env = self.build_env()
        cmd = [cli_tool("mineru-kit"), "webui",
               "--server-name", self.gradio_server_name.get(),
               "--server-port", self.gradio_server_port.get()]
        api_url = self.gradio_api_url.get().strip()
        if api_url:
            cmd += ["--api-url", api_url]
        if self.gradio_enable_example.get():
            cmd.append("--enable-example")
        if self.gradio_enable_api.get():
            cmd.append("--enable-api")
        self.log(f"[+] 启动 Gradio WebUI: {' '.join(cmd)}")

        def run():
            try:
                self.gradio_process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                       text=True, encoding='utf-8', errors='replace')
                for line in self.gradio_process.stdout:
                    self.log(line.strip())
                self.log("[*] Gradio 已停止。")
            except Exception as e:
                self.log(f"[!] Gradio 异常: {e}")
                self.gradio_process = None

        threading.Thread(target=run, daemon=True).start()

    def stop_gradio(self):
        if self.gradio_process and self.gradio_process.poll() is None:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.gradio_process.pid)], capture_output=True)
            self.gradio_process = None
            self.log("[!] Gradio 已终止。")
        else:
            self.log("[-] Gradio 未在运行。")

    # ---------- GGUF 控制 ----------
    def start_gguf(self):
        self.save_config()
        if self.llama_process and self.llama_process.poll() is None:
            self.log("[-] GGUF 服务已在运行。")
            return
        llama = self.llama_path.get().strip()
        if not llama or not os.path.isfile(llama):
            self.log("[-] 请先选择有效的 llama-server 可执行文件。")
            return
        env = self.build_env()
        for bin_dir in (os.path.join(APP_DIR, "bin"), os.path.join(VENV_DIR, "bin") if VENV_DIR else ""):
            if bin_dir and os.path.isdir(bin_dir):
                env["PATH"] = bin_dir + os.pathsep + env.get("PATH", "")
        cmd = [
            llama, "-m", self.model_path.get(), "--mmproj", self.mmproj_path.get(),
            "-a", "MinerU2.5-Pro-2605-1.2B", "--host", "127.0.0.1", "--port", self.port.get(),
            "-ngl", self.gpu_layers.get(), "-c", self.ctx_size.get(), "-b", self.batch_size.get(),
            "--special", "--image-min-tokens", "1024"
        ]
        if self.use_fa.get():
            cmd.extend(["-fa", "on"])
        self.log(f"[+] 启动 GGUF: {' '.join(cmd)}")

        def run():
            try:
                self.llama_process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                      text=True, encoding='utf-8', errors='replace')
                for line in self.llama_process.stdout:
                    self.log(line.strip())
            except Exception as e:
                self.log(f"[!] GGUF 服务异常: {e}")
                self.llama_process = None

        threading.Thread(target=run, daemon=True).start()

    def stop_gguf(self):
        if self.llama_process and self.llama_process.poll() is None:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.llama_process.pid)], capture_output=True)
            self.llama_process = None
            self.log("[!] GGUF 服务已终止。")
        else:
            self.log("[-] GGUF 服务未在运行。")

    # ---------- MinerU 解析 ----------
    def start_mineru(self):
        self.save_config()
        input_p = self.input_path.get().strip()
        output_p = self.output_path.get().strip()
        if not input_p or not output_p:
            self.log("[-] 必须指定输入路径和输出目录。")
            return
        if not os.path.exists(input_p):
            self.log(f"[-] 输入路径不存在: {input_p}")
            return
        if not os.path.isdir(output_p):
            try:
                os.makedirs(output_p, exist_ok=True)
            except Exception as e:
                self.log(f"[-] 无法创建输出目录: {e}")
                return

        if self.mineru_process and self.mineru_process.poll() is None:
            self.log("[-] 已有解析任务在运行，请先终止。")
            return

        tier = self.resolve_tier()
        is_gguf = (self.tab_view.get() == "GGUF 服务")

        # MinerU 4.x：位置参数 + -o + --tier / --ocr-mode / --disable-image-analysis
        cmd = [cli_tool("mineru-kit"), "parse", input_p, "-o", output_p,
               "--tier", tier, "--ocr-mode", self.method.get() or "auto",
               "-f", "markdown", "-v"]
        if not self.enable_img_analysis.get():
            cmd.append("--disable-image-analysis")
        extra = self.extra_args.get().strip()
        if extra:
            cmd.extend(extra.split())

        env = self.apply_model_env(self.build_env())
        env["CUDA_VISIBLE_DEVICES"] = self.cuda_visible.get().strip() or "0"
        if is_gguf:
            port = self.port.get().strip() or "30000"
            env["MINERU_MODEL_VLM_SERVER_URL"] = f"http://127.0.0.1:{port}"
            self.log(f"[i] 使用 llama-server 作为远程 VLM: http://127.0.0.1:{port}")

        self.log(f"\n[+] 开始解析 (tier={tier}): {' '.join(cmd)}")

        def run():
            try:
                self.mineru_process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                       text=True, encoding='utf-8', errors='replace')
                for line in self.mineru_process.stdout:
                    line = line.strip()
                    if line:
                        self.log(line)
                ret = self.mineru_process.wait()
                if ret == 0:
                    self.log("[+] 解析完成。")
                    if self.enable_convert.get() and self.output_format.get() != "Markdown":
                        self.convert_output_format()
                else:
                    self.log(f"[-] 解析失败，返回码: {ret}")
            except FileNotFoundError:
                self.log("[!] 找不到 mineru-kit 命令。")
                self.log("    请确认 MinerU 4.x 已安装在当前虚拟环境，或把启动脚本放进 .venv 目录。")
            except Exception as e:
                self.log(f"[!] 解析线程异常: {e}")
            finally:
                self.mineru_process = None

        threading.Thread(target=run, daemon=True).start()

    def stop_mineru(self):
        if self.mineru_process and self.mineru_process.poll() is None:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.mineru_process.pid)], capture_output=True)
            self.mineru_process = None
            self.log("[!] 解析任务已终止。")
        else:
            self.log("[-] 解析任务未在运行。")

    # ---------- 输出转换 ----------
    def convert_output_format(self):
        fmt = self.output_format.get()
        md_files = glob.glob(os.path.join(self.output_path.get(), "**", "*.md"), recursive=True)
        if not md_files:
            self.log("[-] 未找到 Markdown 文件。")
            return
        target_md = max(md_files, key=os.path.getsize)
        ext = "docx" if fmt == "Docx" else "pdf"
        output_file = os.path.splitext(target_md)[0] + f".{ext}"
        pandoc = shutil.which("pandoc")
        if not pandoc:
            self.log("[!] 未找到 pandoc，跳过格式转换。")
            return
        cmd = [pandoc, target_md, "-o", output_file]
        if ext == "pdf":
            cmd += ["--pdf-engine=xelatex"]
        try:
            subprocess.run(cmd, check=True, capture_output=True, text=True)
            self.log(f"[+] 已生成: {output_file}")
        except subprocess.CalledProcessError as e:
            self.log(f"[-] 转换失败: {e.stderr}")

    def on_closing(self):
        self.stop_gguf()
        self.stop_mineru()
        self.stop_api()
        self.stop_gradio()
        self.stop_download()
        self.destroy()


if __name__ == "__main__":
    app = MinerULauncher()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
