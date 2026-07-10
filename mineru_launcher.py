import customtkinter as ctk
from tkinter import filedialog, messagebox
import subprocess
import threading
import os
import json
import glob
import shutil

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

CONFIG_FILE = "mineru_gui_config.json"

class MinerULauncher(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("MinerU 全功能控制台 v8.0 (支持 API/Gradio)")
        self.geometry("1200x950")
        self.minsize(1100, 800)

        # 进程管理
        self.llama_process = None
        self.mineru_process = None
        self.api_process = None
        self.gradio_process = None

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
            "use_fa", "http_backend", "model_source", "model_name", "pdf_model_path", "offline_mode", 
            "engine_type", "engine_backend", "max_model_len", "gpu_mem_util", 
            "enforce_eager", "extra_args", "cuda_visible", "input_path", "output_path", "effort", 
            "method", "lang", "output_format", "enable_convert", "enable_formula", "enable_table", 
            "enable_img_analysis",
            # 服务端配置
            "api_host", "api_port", "api_enable_preload",
            "gradio_server_name", "gradio_server_port", "gradio_api_url",
            "gradio_enable_example", "gradio_enable_http_client", "gradio_enable_api"
        ]

        self.build_gguf_tab()
        self.build_local_engine_tab()
        self.build_server_tab()
        self.build_right_panel()
        self.create_log_frame()

        self.tab_view.configure(command=self.on_tab_changed)
        self.load_config()

    def on_tab_changed(self):
        current = self.tab_view.get()
        if current == "GGUF 服务":
            backend = self.http_backend.get()
        elif current == "本地引擎":
            backend = self.engine_backend.get()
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

        ctk.CTkLabel(scroll, text="GGUF 服务端配置 (llama-server)", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)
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

        ctk.CTkLabel(scroll, text="HTTP 客户端类型:").pack(anchor="w", padx=20, pady=(10, 0))
        self.http_backend = ctk.CTkOptionMenu(scroll, values=["hybrid-http-client", "vlm-http-client"])
        self.http_backend.set("hybrid-http-client")
        self.http_backend.pack(fill="x", padx=20, pady=2)

        btn_frame = ctk.CTkFrame(scroll, fg_color="transparent")
        btn_frame.pack(pady=15)
        ctk.CTkButton(btn_frame, text="▶ 启动 GGUF 服务", command=self.start_gguf, fg_color="darkred").pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="⏹ 关闭", command=self.stop_gguf, fg_color="gray", width=60).pack(side="right", padx=5)

    # ---------- 本地引擎选项卡 ----------
    def build_local_engine_tab(self):
        scroll = ctk.CTkScrollableFrame(self.tab_view.tab("本地引擎"))
        scroll.pack(fill="both", expand=True, padx=5, pady=5)

        ctk.CTkLabel(scroll, text="本地引擎配置 (直接调用 VLM/Hybrid)", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)

        ctk.CTkLabel(scroll, text="模型源策略", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(10, 0))
        self.model_source = self.add_option_menu(scroll, "", [
            "Local (仅读取下方指定的本地目录)", 
            "ModelScope", 
            "HuggingFace", 
            "Auto"
        ])
        self.model_source.set("Local (仅读取下方指定的本地目录)")

        self.model_name = self.add_file_picker(scroll, "主视觉模型目录 (绝对路径):", "选择", is_dir=True)
        self.pdf_model_path = self.add_file_picker(scroll, "辅助版面模型目录 (可选):", "选择", is_dir=True)

        self.offline_mode = ctk.CTkCheckBox(scroll, text="强制离线 (HF_HUB_OFFLINE=1)")
        self.offline_mode.pack(anchor="w", padx=20, pady=5)

        ctk.CTkLabel(scroll, text="推理引擎与后端", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(15, 0))
        self.engine_type = self.add_option_menu(scroll, "推理引擎:", ["lmdeploy", "vllm"])
        self.engine_backend = self.add_option_menu(scroll, "引擎后端类型:", ["hybrid-engine", "vlm-engine", "pipeline"])
        self.engine_backend.set("hybrid-engine")

        ctk.CTkLabel(scroll, text="引擎高阶参数", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(15, 0))
        self.max_model_len = self.add_entry(scroll, "--max-model-len:", "8192")
        self.gpu_mem_util = self.add_entry(scroll, "--gpu-memory-utilization:", "0.85")
        self.enforce_eager = ctk.CTkCheckBox(scroll, text="启用 --enforce-eager (LMDeploy专用)")
        self.enforce_eager.pack(anchor="w", padx=20, pady=2)
        self.enforce_eager.select()
        self.extra_args = self.add_entry(scroll, "其他自定义参数:", "")
        self.cuda_visible = self.add_entry(scroll, "CUDA_VISIBLE_DEVICES:", "0")

    # ---------- 服务端选项卡 ----------
    def build_server_tab(self):
        tab = self.tab_view.tab("服务端")
        scroll = ctk.CTkScrollableFrame(tab, label_text="服务管理")
        scroll.pack(fill="both", expand=True, padx=5, pady=5)

        # ---- mineru-api ----
        api_frame = ctk.CTkFrame(scroll)
        api_frame.pack(fill="x", padx=10, pady=10)
        ctk.CTkLabel(api_frame, text="MinerU FastAPI 服务", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=10, pady=(10, 0))

        self.api_host = self.add_entry(api_frame, "监听地址 (--host):", "127.0.0.1")
        self.api_port = self.add_entry(api_frame, "端口 (--port):", "8000")
        self.api_enable_preload = ctk.CTkCheckBox(api_frame, text="启动时预加载 VLM 模型 (--enable-vlm-preload)")
        self.api_enable_preload.pack(anchor="w", padx=20, pady=5)

        api_btn_frame = ctk.CTkFrame(api_frame, fg_color="transparent")
        api_btn_frame.pack(pady=5)
        ctk.CTkButton(api_btn_frame, text="▶ 启动 API 服务", command=self.start_api, fg_color="darkgreen").pack(side="left", padx=5)
        ctk.CTkButton(api_btn_frame, text="⏹ 停止 API", command=self.stop_api, fg_color="gray", width=70).pack(side="left", padx=5)

        api_info = ("提示：启动后访问 http://" + self.api_port.get() if hasattr(self, 'api_port') else "8000") + "/docs 查看 API 文档。\n"
        api_info += "• 健康检查: GET /health\n"
        api_info += "• 异步解析: POST /tasks\n"
        api_info += "• 同步解析: POST /file_parse\n"
        api_info += "• 任务查询: GET /tasks/{task_id}\n"
        api_info += "可用 curl 或 Python requests 调用。"
        ctk.CTkLabel(api_frame, text=api_info, justify="left", text_color="gray").pack(anchor="w", padx=20, pady=(0, 10))

        # ---- mineru-gradio ----
        gradio_frame = ctk.CTkFrame(scroll)
        gradio_frame.pack(fill="x", padx=10, pady=10)
        ctk.CTkLabel(gradio_frame, text="Gradio WebUI", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=10, pady=(10, 0))

        self.gradio_server_name = self.add_entry(gradio_frame, "服务器名称 (--server-name):", "127.0.0.1")
        self.gradio_server_port = self.add_entry(gradio_frame, "端口 (--server-port):", "7860")
        self.gradio_api_url = self.add_entry(gradio_frame, "API 地址 (--api-url, 留空自动拉起):", "")

        chk_frame = ctk.CTkFrame(gradio_frame, fg_color="transparent")
        chk_frame.pack(fill="x", padx=20, pady=5)
        self.gradio_enable_example = ctk.CTkCheckBox(chk_frame, text="启用示例文件")
        self.gradio_enable_example.pack(side="left", padx=5)
        self.gradio_enable_http_client = ctk.CTkCheckBox(chk_frame, text="启用 HTTP 客户端选项")
        self.gradio_enable_http_client.pack(side="left", padx=5)
        self.gradio_enable_api = ctk.CTkCheckBox(chk_frame, text="启用 Gradio API")
        self.gradio_enable_api.pack(side="left", padx=5)

        gradio_btn_frame = ctk.CTkFrame(gradio_frame, fg_color="transparent")
        gradio_btn_frame.pack(pady=5)
        ctk.CTkButton(gradio_btn_frame, text="▶ 启动 Gradio", command=self.start_gradio, fg_color="darkgreen").pack(side="left", padx=5)
        ctk.CTkButton(gradio_btn_frame, text="⏹ 停止 Gradio", command=self.stop_gradio, fg_color="gray", width=70).pack(side="left", padx=5)

        gradio_info = ("浏览器访问 http://" + self.gradio_server_port.get() if hasattr(self, 'gradio_server_port') else "7860") + " 使用 WebUI。\n"
        gradio_info += "• 若不指定 API 地址，Gradio 会自动拉起本地 mineru-api 服务。\n"
        gradio_info += "• 可上传 PDF、图片、DOCX、PPTX、XLSX 文件进行解析。"
        ctk.CTkLabel(gradio_frame, text=gradio_info, justify="left", text_color="gray").pack(anchor="w", padx=20, pady=(0, 10))

    # ---------- 右侧解析任务面板 ----------
    def build_right_panel(self):
        frame = self.right_scroll
        ctk.CTkLabel(frame, text="MinerU 解析任务", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)

        self.input_path = self.add_file_picker(frame, "输入文件/目录 (-p):", "选择", is_mineru_input=True)
        self.output_path = self.add_file_picker(frame, "输出目录 (-o):", "选择", is_dir=True)

        ctk.CTkLabel(frame, text="当前后端:").pack(anchor="w", padx=20, pady=(5, 0))
        self.backend_label = ctk.CTkLabel(frame, text="hybrid-engine", font=ctk.CTkFont(weight="bold"))
        self.backend_label.pack(anchor="w", padx=20, pady=2)

        self.effort = self.add_option_menu(frame, "解析强度:", ["medium", "high"])
        self.effort.set("high")
        self.method = self.add_option_menu(frame, "解析方法:", ["auto", "txt", "ocr"])
        self.lang = self.add_option_menu(frame, "文档语言:", ["", "ch", "ch_server", "korean", "ta", "te", "ka", "th", "el", "arabic"])
        self.output_format = self.add_option_menu(frame, "输出格式:", ["Markdown", "Docx", "PDF"])

        self.enable_convert = ctk.CTkCheckBox(frame, text="启用 Pandoc 后处理转换")
        self.enable_convert.pack(pady=2, anchor="w", padx=20)
        self.enable_convert.select()

        self.enable_formula = ctk.CTkCheckBox(frame, text="解析公式 (-f)")
        self.enable_formula.pack(pady=2, anchor="w", padx=20)
        self.enable_formula.select()

        self.enable_table = ctk.CTkCheckBox(frame, text="解析表格 (-t)")
        self.enable_table.pack(pady=2, anchor="w", padx=20)
        self.enable_table.select()

        self.enable_img_analysis = ctk.CTkCheckBox(frame, text="图表分析 (--image-analysis)")
        self.enable_img_analysis.pack(pady=2, anchor="w", padx=20)
        self.enable_img_analysis.select()

        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.pack(pady=15)
        ctk.CTkButton(btn_frame, text="▶ 开始解析", command=self.start_mineru, fg_color="darkgreen").pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="⏹ 终止", command=self.stop_mineru, fg_color="gray", width=60).pack(side="right", padx=5)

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

    # ---------- 核心：更新 mineru.json (本地模式) ----------
    def update_mineru_json(self, source, vlm_path=None, pdf_path=None):
        if source != "local":
            return
        home_dir = os.path.expanduser("~")
        json_path = os.path.join(home_dir, "mineru.json")
        config_data = {}
        if os.path.exists(json_path):
            try:
                with open(json_path, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
            except:
                pass
        config_data["model-source"] = "local"
        if "models-dir" not in config_data:
            config_data["models-dir"] = {}
        if vlm_path and os.path.exists(vlm_path):
            config_data["models-dir"]["vlm"] = os.path.abspath(vlm_path)
        if pdf_path and os.path.exists(pdf_path):
            config_data["models-dir"]["pipeline"] = os.path.abspath(pdf_path)
        try:
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(config_data, f, indent=4, ensure_ascii=False)
            self.log(f"[✓] mineru.json 已更新：source=local, vlm={vlm_path}")
        except Exception as e:
            self.log(f"[-] 写入 mineru.json 失败: {e}")

    # ---------- 服务进程管理 ----------
    def start_api(self):
        self.save_config()
        if self.api_process and self.api_process.poll() is None:
            self.log("[-] API 服务已在运行。")
            return
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        cmd = ["mineru-api",
               "--host", self.api_host.get(),
               "--port", self.api_port.get()]
        if self.api_enable_preload.get():
            cmd.extend(["--enable-vlm-preload", "True"])
        self.log(f"[+] 启动 API 服务: {' '.join(cmd)}")
        def run():
            self.api_process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                text=True, encoding='utf-8', errors='replace')
            for line in self.api_process.stdout:
                self.log(line.strip())
            self.log("[*] API 服务已停止。")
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
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        cmd = ["mineru-gradio",
               "--server-name", self.gradio_server_name.get(),
               "--server-port", self.gradio_server_port.get()]
        api_url = self.gradio_api_url.get().strip()
        if api_url:
            cmd += ["--api-url", api_url]
        if self.gradio_enable_example.get():
            cmd.append("--enable-example")
        if self.gradio_enable_http_client.get():
            cmd.append("--enable-http-client")
        if self.gradio_enable_api.get():
            cmd.append("--enable-api")
        self.log(f"[+] 启动 Gradio WebUI: {' '.join(cmd)}")
        def run():
            self.gradio_process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                   text=True, encoding='utf-8', errors='replace')
            for line in self.gradio_process.stdout:
                self.log(line.strip())
            self.log("[*] Gradio 已停止。")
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
        env = os.environ.copy()
        bin_dir = os.path.join(os.path.dirname(__file__), "bin")
        if os.path.exists(bin_dir):
            env["PATH"] = bin_dir + os.pathsep + env.get("PATH", "")
        cmd = [
            self.llama_path.get(), "-m", self.model_path.get(), "--mmproj", self.mmproj_path.get(),
            "-a", "MinerU2.5-Pro-2605-1.2B", "--host", "127.0.0.1", "--port", self.port.get(),
            "-ngl", self.gpu_layers.get(), "-c", self.ctx_size.get(), "-b", self.batch_size.get(),
            "--special", "--image-min-tokens", "1024"
        ]
        if self.use_fa.get():
            cmd.extend(["-fa", "on"])
        self.log(f"[+] 启动 GGUF: {' '.join(cmd)}")
        def run():
            self.llama_process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                  text=True, encoding='utf-8', errors='replace')
            for line in self.llama_process.stdout:
                self.log(line.strip())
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
        input_p = self.input_path.get()
        output_p = self.output_path.get()
        if not input_p or not output_p:
            self.log("[-] 必须指定输入路径和输出目录。")
            return

        is_gguf = (self.tab_view.get() == "GGUF 服务")
        backend = self.http_backend.get() if is_gguf else self.engine_backend.get()

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"

        source_map = {
            "Auto": "auto",
            "ModelScope": "modelscope",
            "HuggingFace": "huggingface",
            "Local (仅读取下方指定的本地目录)": "local"
        }
        selected = source_map.get(self.model_source.get(), "local")

        if selected != "auto":
            env["MINERU_MODEL_SOURCE"] = selected
        else:
            env.pop("MINERU_MODEL_SOURCE", None)

        if not is_gguf:
            vlm_path = self.model_name.get().strip()
            pdf_path = self.pdf_model_path.get().strip()
            if selected == "local":
                self.update_mineru_json("local", vlm_path, pdf_path)
            if self.offline_mode.get():
                env["HF_HUB_OFFLINE"] = "1"
                env["TRANSFORMERS_OFFLINE"] = "1"
                self.log("[🛡️] 离线模式已激活。")

        cmd = ["mineru", "-p", input_p, "-o", output_p, "-b", backend]
        if backend.startswith("hybrid"):
            cmd += ["--effort", self.effort.get()]
        if self.method.get() != "auto":
            cmd += ["-m", self.method.get()]
        if self.lang.get():
            cmd += ["-l", self.lang.get()]
        if not self.enable_formula.get():
            cmd += ["-f", "False"]
        if not self.enable_table.get():
            cmd += ["-t", "False"]
        if self.enable_img_analysis.get():
            cmd += ["--image-analysis", "True"]

        if backend.endswith("http-client"):
            cmd += ["-u", f"http://127.0.0.1:{self.port.get()}"]
        else:
            cmd += ["--engine", self.engine_type.get()]
            if self.max_model_len.get():
                cmd += ["--max-model-len", self.max_model_len.get()]
            if self.gpu_mem_util.get():
                cmd += ["--gpu-memory-utilization", self.gpu_mem_util.get()]
            if self.enforce_eager.get():
                cmd.append("--enforce-eager")
            extra = self.extra_args.get().strip()
            if extra:
                cmd.extend(extra.split())
            env["CUDA_VISIBLE_DEVICES"] = self.cuda_visible.get().strip() or "0"

        self.log(f"\n[+] 开始解析: {' '.join(cmd)}")

        def run():
            try:
                self.mineru_process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                       text=True, encoding='utf-8', errors='replace')
                for line in self.mineru_process.stdout:
                    self.log(line.strip())
                ret = self.mineru_process.wait()
                if ret == 0:
                    self.log("[+] 解析完成。")
                    if self.enable_convert.get() and self.output_format.get() != "Markdown":
                        self.convert_output_format()
                else:
                    self.log(f"[-] 解析失败，返回码: {ret}")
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
            self.log("[!] 未找到 pandoc。")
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
        self.destroy()

if __name__ == "__main__":
    app = MinerULauncher()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()