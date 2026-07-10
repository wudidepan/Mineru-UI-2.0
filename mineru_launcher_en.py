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
        self.title("MinerU Full-Feature Console v8.0 (API/Gradio Supported)")
        self.geometry("1200x950")
        self.minsize(1100, 800)

        # Process management
        self.llama_process = None
        self.mineru_process = None
        self.api_process = None
        self.gradio_process = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)

        # Left tabs: GGUF / Local Engine / Server
        self.tab_view = ctk.CTkTabview(self)
        self.tab_view.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        self.tab_view.add("GGUF Server")
        self.tab_view.add("Local Engine")
        self.tab_view.add("Server")
        self.tab_view.set("Local Engine")
        
        # Right parsing task panel (scrollable)
        self.right_scroll = ctk.CTkScrollableFrame(self, label_text="Parsing Tasks")
        self.right_scroll.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")

        # Configuration registry (includes all widget names to be persisted)
        self.config_keys = [
            "llama_path", "model_path", "mmproj_path", "port", "ctx_size", "gpu_layers", "batch_size", 
            "use_fa", "http_backend", "model_source", "model_name", "pdf_model_path", "offline_mode", 
            "engine_type", "engine_backend", "max_model_len", "gpu_mem_util", 
            "enforce_eager", "extra_args", "cuda_visible", "input_path", "output_path", "effort", 
            "method", "lang", "output_format", "enable_convert", "enable_formula", "enable_table", 
            "enable_img_analysis",
            # Server configuration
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
        if current == "GGUF Server":
            backend = self.http_backend.get()
        elif current == "Local Engine":
            backend = self.engine_backend.get()
        else:
            backend = "N/A (Server Mode)"
        self.backend_label.configure(text=backend)

    # ---------- Logging ----------
    def create_log_frame(self):
        frame = ctk.CTkFrame(self)
        frame.grid(row=1, column=0, columnspan=2, padx=10, pady=10, sticky="nsew")
        self.log_box = ctk.CTkTextbox(frame, height=180)
        self.log_box.pack(fill="both", expand=True, padx=5, pady=5)
        self.log("System ready. Supports local parsing, API services, and WebUI.")

    def log(self, message):
        try:
            self.log_box.insert("end", message + "\n")
            self.log_box.see("end")
        except Exception:
            safe = message.encode("ascii", errors="replace").decode("ascii")
            self.log_box.insert("end", safe + "\n")
            self.log_box.see("end")

    # ---------- GGUF Tab ----------
    def build_gguf_tab(self):
        scroll = ctk.CTkScrollableFrame(self.tab_view.tab("GGUF Server"))
        scroll.pack(fill="both", expand=True, padx=5, pady=5)

        ctk.CTkLabel(scroll, text="GGUF Server Configuration (llama-server)", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)
        self.llama_path = self.add_file_picker(scroll, "llama-server Path:", "Browse")
        self.model_path = self.add_file_picker(scroll, "Main Model (.gguf):", "Browse")
        self.mmproj_path = self.add_file_picker(scroll, "Vision Module (mmproj.gguf):", "Browse")

        self.port = self.add_entry(scroll, "Server Port (--port):", "30000")
        self.ctx_size = self.add_entry(scroll, "Context Window (-c):", "8192")
        self.gpu_layers = self.add_entry(scroll, "GPU Offload Layers (-ngl):", "99")
        self.batch_size = self.add_entry(scroll, "Batch Size (-b):", "512")

        self.use_fa = ctk.CTkCheckBox(scroll, text="Enable Flash Attention (-fa)")
        self.use_fa.pack(pady=5, anchor="w", padx=20)
        self.use_fa.select()

        ctk.CTkLabel(scroll, text="HTTP Client Type:").pack(anchor="w", padx=20, pady=(10, 0))
        self.http_backend = ctk.CTkOptionMenu(scroll, values=["hybrid-http-client", "vlm-http-client"])
        self.http_backend.set("hybrid-http-client")
        self.http_backend.pack(fill="x", padx=20, pady=2)

        btn_frame = ctk.CTkFrame(scroll, fg_color="transparent")
        btn_frame.pack(pady=15)
        ctk.CTkButton(btn_frame, text="▶ Start GGUF Server", command=self.start_gguf, fg_color="darkred").pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="⏹ Stop", command=self.stop_gguf, fg_color="gray", width=60).pack(side="right", padx=5)

    # ---------- Local Engine Tab ----------
    def build_local_engine_tab(self):
        scroll = ctk.CTkScrollableFrame(self.tab_view.tab("Local Engine"))
        scroll.pack(fill="both", expand=True, padx=5, pady=5)

        ctk.CTkLabel(scroll, text="Local Engine Configuration (Direct VLM/Hybrid Invocation)", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)

        ctk.CTkLabel(scroll, text="Model Source Strategy", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(10, 0))
        self.model_source = self.add_option_menu(scroll, "", [
            "Local (Read from local directory only)", 
            "ModelScope", 
            "HuggingFace", 
            "Auto"
        ])
        self.model_source.set("Local (Read from local directory only)")

        self.model_name = self.add_file_picker(scroll, "Main Vision Model Directory (Absolute Path):", "Browse", is_dir=True)
        self.pdf_model_path = self.add_file_picker(scroll, "Auxiliary Layout Model Directory (Optional):", "Browse", is_dir=True)

        self.offline_mode = ctk.CTkCheckBox(scroll, text="Force Offline (HF_HUB_OFFLINE=1)")
        self.offline_mode.pack(anchor="w", padx=20, pady=5)

        ctk.CTkLabel(scroll, text="Inference Engine & Backend", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(15, 0))
        self.engine_type = self.add_option_menu(scroll, "Inference Engine:", ["lmdeploy", "vllm"])
        self.engine_backend = self.add_option_menu(scroll, "Engine Backend Type:", ["hybrid-engine", "vlm-engine", "pipeline"])
        self.engine_backend.set("hybrid-engine")

        ctk.CTkLabel(scroll, text="Advanced Engine Parameters", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(15, 0))
        self.max_model_len = self.add_entry(scroll, "--max-model-len:", "8192")
        self.gpu_mem_util = self.add_entry(scroll, "--gpu-memory-utilization:", "0.85")
        self.enforce_eager = ctk.CTkCheckBox(scroll, text="Enable --enforce-eager (LMDeploy only)")
        self.enforce_eager.pack(anchor="w", padx=20, pady=2)
        self.enforce_eager.select()
        self.extra_args = self.add_entry(scroll, "Additional Custom Arguments:", "")
        self.cuda_visible = self.add_entry(scroll, "CUDA_VISIBLE_DEVICES:", "0")

    # ---------- Server Tab ----------
    def build_server_tab(self):
        tab = self.tab_view.tab("Server")
        scroll = ctk.CTkScrollableFrame(tab, label_text="Service Management")
        scroll.pack(fill="both", expand=True, padx=5, pady=5)

        # ---- mineru-api ----
        api_frame = ctk.CTkFrame(scroll)
        api_frame.pack(fill="x", padx=10, pady=10)
        ctk.CTkLabel(api_frame, text="MinerU FastAPI Service", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=10, pady=(10, 0))

        self.api_host = self.add_entry(api_frame, "Listen Address (--host):", "127.0.0.1")
        self.api_port = self.add_entry(api_frame, "Port (--port):", "8000")
        self.api_enable_preload = ctk.CTkCheckBox(api_frame, text="Preload VLM Model on Startup (--enable-vlm-preload)")
        self.api_enable_preload.pack(anchor="w", padx=20, pady=5)

        api_btn_frame = ctk.CTkFrame(api_frame, fg_color="transparent")
        api_btn_frame.pack(pady=5)
        ctk.CTkButton(api_btn_frame, text="▶ Start API Service", command=self.start_api, fg_color="darkgreen").pack(side="left", padx=5)
        ctk.CTkButton(api_btn_frame, text="⏹ Stop API", command=self.stop_api, fg_color="gray", width=70).pack(side="left", padx=5)

        api_info = ("Tip: After starting, visit http://" + self.api_port.get() if hasattr(self, 'api_port') else "8000") + "/docs to view API documentation.\n"
        api_info += "• Health Check: GET /health\n"
        api_info += "• Async Parsing: POST /tasks\n"
        api_info += "• Sync Parsing: POST /file_parse\n"
        api_info += "• Task Query: GET /tasks/{task_id}\n"
        api_info += "Can be called via curl or Python requests."
        ctk.CTkLabel(api_frame, text=api_info, justify="left", text_color="gray").pack(anchor="w", padx=20, pady=(0, 10))

        # ---- mineru-gradio ----
        gradio_frame = ctk.CTkFrame(scroll)
        gradio_frame.pack(fill="x", padx=10, pady=10)
        ctk.CTkLabel(gradio_frame, text="Gradio WebUI", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=10, pady=(10, 0))

        self.gradio_server_name = self.add_entry(gradio_frame, "Server Name (--server-name):", "127.0.0.1")
        self.gradio_server_port = self.add_entry(gradio_frame, "Port (--server-port):", "7860")
        self.gradio_api_url = self.add_entry(gradio_frame, "API URL (--api-url, leave empty to auto-launch):", "")

        chk_frame = ctk.CTkFrame(gradio_frame, fg_color="transparent")
        chk_frame.pack(fill="x", padx=20, pady=5)
        self.gradio_enable_example = ctk.CTkCheckBox(chk_frame, text="Enable Example Files")
        self.gradio_enable_example.pack(side="left", padx=5)
        self.gradio_enable_http_client = ctk.CTkCheckBox(chk_frame, text="Enable HTTP Client Option")
        self.gradio_enable_http_client.pack(side="left", padx=5)
        self.gradio_enable_api = ctk.CTkCheckBox(chk_frame, text="Enable Gradio API")
        self.gradio_enable_api.pack(side="left", padx=5)

        gradio_btn_frame = ctk.CTkFrame(gradio_frame, fg_color="transparent")
        gradio_btn_frame.pack(pady=5)
        ctk.CTkButton(gradio_btn_frame, text="▶ Start Gradio", command=self.start_gradio, fg_color="darkgreen").pack(side="left", padx=5)
        ctk.CTkButton(gradio_btn_frame, text="⏹ Stop Gradio", command=self.stop_gradio, fg_color="gray", width=70).pack(side="left", padx=5)

        gradio_info = ("Visit http://127.0.0.1:" + self.gradio_server_port.get() if hasattr(self, 'gradio_server_port') else "7860") + " in your browser to use the WebUI.\n"
        gradio_info += "• If no API URL is specified, Gradio will automatically launch a local mineru-api service.\n"
        gradio_info += "• You can upload PDF, Image, DOCX, PPTX, and XLSX files for parsing."
        ctk.CTkLabel(gradio_frame, text=gradio_info, justify="left", text_color="gray").pack(anchor="w", padx=20, pady=(0, 10))

    # ---------- Right Parsing Task Panel ----------
    def build_right_panel(self):
        frame = self.right_scroll
        ctk.CTkLabel(frame, text="MinerU Parsing Tasks", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)

        self.input_path = self.add_file_picker(frame, "Input File/Directory (-p):", "Browse", is_mineru_input=True)
        self.output_path = self.add_file_picker(frame, "Output Directory (-o):", "Browse", is_dir=True)

        ctk.CTkLabel(frame, text="Current Backend:").pack(anchor="w", padx=20, pady=(5, 0))
        self.backend_label = ctk.CTkLabel(frame, text="hybrid-engine", font=ctk.CTkFont(weight="bold"))
        self.backend_label.pack(anchor="w", padx=20, pady=2)

        self.effort = self.add_option_menu(frame, "Parsing Effort:", ["medium", "high"])
        self.effort.set("high")
        self.method = self.add_option_menu(frame, "Parsing Method:", ["auto", "txt", "ocr"])
        self.lang = self.add_option_menu(frame, "Document Language:", ["", "ch", "ch_server", "korean", "ta", "te", "ka", "th", "el", "arabic"])
        self.output_format = self.add_option_menu(frame, "Output Format:", ["Markdown", "Docx", "PDF"])

        self.enable_convert = ctk.CTkCheckBox(frame, text="Enable Pandoc Post-Processing Conversion")
        self.enable_convert.pack(pady=2, anchor="w", padx=20)
        self.enable_convert.select()

        self.enable_formula = ctk.CTkCheckBox(frame, text="Parse Formulas (-f)")
        self.enable_formula.pack(pady=2, anchor="w", padx=20)
        self.enable_formula.select()

        self.enable_table = ctk.CTkCheckBox(frame, text="Parse Tables (-t)")
        self.enable_table.pack(pady=2, anchor="w", padx=20)
        self.enable_table.select()

        self.enable_img_analysis = ctk.CTkCheckBox(frame, text="Image Analysis (--image-analysis)")
        self.enable_img_analysis.pack(pady=2, anchor="w", padx=20)
        self.enable_img_analysis.select()

        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.pack(pady=15)
        ctk.CTkButton(btn_frame, text="▶ Start Parsing", command=self.start_mineru, fg_color="darkgreen").pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="⏹ Terminate", command=self.stop_mineru, fg_color="gray", width=60).pack(side="right", padx=5)

    # ---------- Widget Factories ----------
    def add_file_picker(self, parent, label_text, btn_text, is_dir=False, is_mineru_input=False):
        lbl = ctk.CTkLabel(parent, text=label_text)
        lbl.pack(anchor="w", padx=20, pady=(5, 0))
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=2)
        entry = ctk.CTkEntry(row)
        entry.pack(side="left", fill="x", expand=True, padx=(0, 5))

        def pick():
            path = filedialog.askdirectory() if is_dir else filedialog.askopenfilename(
                filetypes=[("Supported Files", "*.pdf;*.docx;*.pptx;*.xlsx;*.png;*.jpg;*.jpeg")] if is_mineru_input else [("All Files", "*.*")])
            if path:
                entry.delete(0, 'end')
                entry.insert(0, path)

        ctk.CTkButton(row, text=btn_text, width=60, command=pick).pack(side="right")
        return entry

    def add_entry(self, parent, label_text, default_val):
        """Create a labeled entry field (no button)"""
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

    # ---------- Configuration Persistence ----------
    def save_config(self):
        config = {"active_tab": self.tab_view.get()}
        for key in self.config_keys:
            widget = getattr(self, key)
            config[key] = widget.get()
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
        except Exception as e:
            self.log(f"[-] Failed to save configuration: {e}")

    def load_config(self):
        if not os.path.exists(CONFIG_FILE):
            return
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
            self.tab_view.set(config.get("active_tab", "Local Engine"))
            for key in self.config_keys:
                if key in config:
                    widget = getattr(self, key)
                    val = config[key]
                    if isinstance(widget, ctk.CTkCheckBox):
                        widget.select() if val else widget.deselect()
                    elif isinstance(widget, ctk.CTkOptionMenu):
                        # Handle legacy Chinese config values gracefully
                        if key == "model_source" and val.startswith("Local"):
                            widget.set("Local (Read from local directory only)")
                        else:
                            widget.set(val)
                    else:
                        widget.delete(0, 'end')
                        widget.insert(0, str(val))
        except Exception as e:
            self.log(f"[-] Failed to load configuration: {e}")

    # ---------- Core: Update mineru.json (Local Mode) ----------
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
            self.log(f"[✓] mineru.json updated: source=local, vlm={vlm_path}")
        except Exception as e:
            self.log(f"[-] Failed to write mineru.json: {e}")

    # ---------- Service Process Management ----------
    def start_api(self):
        self.save_config()
        if self.api_process and self.api_process.poll() is None:
            self.log("[-] API service is already running.")
            return
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        cmd = ["mineru-api",
               "--host", self.api_host.get(),
               "--port", self.api_port.get()]
        if self.api_enable_preload.get():
            cmd.extend(["--enable-vlm-preload", "True"])
        self.log(f"[+] Starting API service: {' '.join(cmd)}")
        def run():
            self.api_process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                text=True, encoding='utf-8', errors='replace')
            for line in self.api_process.stdout:
                self.log(line.strip())
            self.log("[*] API service stopped.")
        threading.Thread(target=run, daemon=True).start()

    def stop_api(self):
        if self.api_process and self.api_process.poll() is None:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.api_process.pid)], capture_output=True)
            self.api_process = None
            self.log("[!] API service terminated.")
        else:
            self.log("[-] API service is not running.")

    def start_gradio(self):
        self.save_config()
        if self.gradio_process and self.gradio_process.poll() is None:
            self.log("[-] Gradio service is already running.")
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
        self.log(f"[+] Starting Gradio WebUI: {' '.join(cmd)}")
        def run():
            self.gradio_process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                   text=True, encoding='utf-8', errors='replace')
            for line in self.gradio_process.stdout:
                self.log(line.strip())
            self.log("[*] Gradio stopped.")
        threading.Thread(target=run, daemon=True).start()

    def stop_gradio(self):
        if self.gradio_process and self.gradio_process.poll() is None:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.gradio_process.pid)], capture_output=True)
            self.gradio_process = None
            self.log("[!] Gradio terminated.")
        else:
            self.log("[-] Gradio is not running.")

    # ---------- GGUF Control ----------
    def start_gguf(self):
        self.save_config()
        if self.llama_process and self.llama_process.poll() is None:
            self.log("[-] GGUF service is already running.")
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
        self.log(f"[+] Starting GGUF: {' '.join(cmd)}")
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
            self.log("[!] GGUF service terminated.")
        else:
            self.log("[-] GGUF service is not running.")

    # ---------- MinerU Parsing ----------
    def start_mineru(self):
        self.save_config()
        input_p = self.input_path.get()
        output_p = self.output_path.get()
        if not input_p or not output_p:
            self.log("[-] Input path and output directory must be specified.")
            return

        is_gguf = (self.tab_view.get() == "GGUF Server")
        backend = self.http_backend.get() if is_gguf else self.engine_backend.get()

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"

        source_map = {
            "Auto": "auto",
            "ModelScope": "modelscope",
            "HuggingFace": "huggingface",
            "Local (Read from local directory only)": "local"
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
                self.log("[🛡️] Offline mode activated.")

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

        self.log(f"\n[+] Starting parsing: {' '.join(cmd)}")

        def run():
            try:
                self.mineru_process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                       text=True, encoding='utf-8', errors='replace')
                for line in self.mineru_process.stdout:
                    self.log(line.strip())
                ret = self.mineru_process.wait()
                if ret == 0:
                    self.log("[+] Parsing completed.")
                    if self.enable_convert.get() and self.output_format.get() != "Markdown":
                        self.convert_output_format()
                else:
                    self.log(f"[-] Parsing failed with return code: {ret}")
            except Exception as e:
                self.log(f"[!] Parsing thread exception: {e}")
            finally:
                self.mineru_process = None

        threading.Thread(target=run, daemon=True).start()

    def stop_mineru(self):
        if self.mineru_process and self.mineru_process.poll() is None:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.mineru_process.pid)], capture_output=True)
            self.mineru_process = None
            self.log("[!] Parsing task terminated.")
        else:
            self.log("[-] Parsing task is not running.")

    # ---------- Output Conversion ----------
    def convert_output_format(self):
        fmt = self.output_format.get()
        md_files = glob.glob(os.path.join(self.output_path.get(), "**", "*.md"), recursive=True)
        if not md_files:
            self.log("[-] No Markdown files found.")
            return
        target_md = max(md_files, key=os.path.getsize)
        ext = "docx" if fmt == "Docx" else "pdf"
        output_file = os.path.splitext(target_md)[0] + f".{ext}"
        pandoc = shutil.which("pandoc")
        if not pandoc:
            self.log("[!] Pandoc not found.")
            return
        cmd = [pandoc, target_md, "-o", output_file]
        if ext == "pdf":
            cmd += ["--pdf-engine=xelatex"]
        try:
            subprocess.run(cmd, check=True, capture_output=True, text=True)
            self.log(f"[+] Generated: {output_file}")
        except subprocess.CalledProcessError as e:
            self.log(f"[-] Conversion failed: {e.stderr}")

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