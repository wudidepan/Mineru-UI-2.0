#!/usr/bin/env python3
"""MinerU 控制台环境工具：一键安装 / 更新 / 清理 / 卸载 / 状态。

只依赖 Python 标准库，系统 Python 和虚拟环境 Python 都能运行。
Windows 下建议双击同目录的 bat 调用。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

# --------------------------------------------------------------------------
# 常量
# --------------------------------------------------------------------------
APP_DIR = Path(__file__).resolve().parent
VENV_CANDIDATES = (APP_DIR, APP_DIR / ".venv", APP_DIR / "venv", APP_DIR.parent)
GUI_CONFIG = APP_DIR / "mineru_gui_config.json"

PYPI_JSON = "https://pypi.org/pypi/mineru/json"
ALIYUN_INDEX = "https://mirrors.aliyun.com/pypi/simple"
TORCH_INDEXES = (
    ("cu132", "https://download.pytorch.org/whl/cu132"),
    ("cu126", "https://download.pytorch.org/whl/cu126"),
)

TIER = "standard"          # 对应界面里的“解析档位”
VLM_ENGINE = "llama-cpp"   # Windows 上可用；lmdeploy 需要 triton
SMALL_BACKEND = "torch"

# 当前引擎组合下真正会用到的模型仓库，其余视为旧模型
KEEP_REPOS = {
    "MinerU-4_models_torch",
    "MinerU2.5-Pro-2605-1.2B-GGUF",
}
KNOWN_REPOS = (
    "MinerU-4_models_torch",
    "MinerU-4_models_onnx",
    "MinerU2.5-Pro-2605-1.2B",
    "MinerU2.5-Pro-2605-1.2B-GGUF",
)

# 已装好 MinerU 时只更新主包，避免 [all]/[torch] 把 CUDA 版 torch 换成 CPU 版
MINERU_PACKAGES = ["mineru", "customtkinter"]
# 全新安装：用 [torch] 带上 transformers/accelerate 等依赖，随后再装 CUDA 版 torch
MINERU_FRESH_PACKAGES = ["mineru[torch]", "customtkinter"]


# --------------------------------------------------------------------------
# 基础输出
# --------------------------------------------------------------------------
def _configure_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def line(char: str = "-", width: int = 64) -> None:
    print(char * width)


def title(text: str) -> None:
    print()
    line("=")
    print(f" {text}")
    line("=")


def ok(text: str) -> None:
    print(f"[OK] {text}")


def info(text: str) -> None:
    print(f"[..] {text}")


def warn(text: str) -> None:
    print(f"[! ] {text}")


def fail(text: str) -> None:
    print(f"[X ] {text}")


def human(size: float) -> str:
    units = ("B", "KB", "MB", "GB", "TB")
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{int(value)} B" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


# --------------------------------------------------------------------------
# 通用工具
# --------------------------------------------------------------------------
def find_venv() -> Path | None:
    for cand in VENV_CANDIDATES:
        if (cand / "Scripts" / "python.exe").is_file():
            return cand
    return None


def venv_python(venv: Path | None = None) -> Path:
    venv = venv or find_venv()
    if venv is None:
        raise SystemExit("未找到虚拟环境，请先运行 一键安装.bat")
    return venv / "Scripts" / "python.exe"


def mineru_kit(venv: Path | None = None) -> Path:
    return venv_python(venv).parent / "mineru-kit.exe"


def run(cmd, *, env=None, capture=False, dry=False) -> tuple[int, str]:
    printable = " ".join(str(part) for part in cmd)
    if not capture:
        print(f"    > {printable}")
    if dry:
        return 0, ""
    try:
        proc = subprocess.run(
            [str(part) for part in cmd],
            cwd=str(APP_DIR),
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=capture,
        )
        output = ((proc.stdout or "") + (proc.stderr or "")) if capture else ""
        return proc.returncode, output
    except FileNotFoundError:
        if not capture:
            fail(f"找不到命令：{cmd[0]}")
        return 127, ""
    except Exception as exc:  # pragma: no cover - 兜底提示
        if not capture:
            fail(f"执行失败：{exc}")
        return 1, ""


def dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    if path.is_file():
        try:
            return path.stat().st_size
        except OSError:
            return 0
    total = 0
    for root, _dirs, files in os.walk(path, onerror=lambda _e: None):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                pass
    return total


def remove_path(path: Path) -> int:
    """删除文件/目录，返回释放的字节数；Windows 只读文件会自动放开。"""
    if not path.exists():
        return 0
    size = dir_size(path)

    def _on_error(func, target, _exc):
        try:
            os.chmod(target, stat.S_IWRITE)
            func(target)
        except Exception:
            pass

    if path.is_dir():
        shutil.rmtree(path, onerror=_on_error)
    else:
        try:
            path.unlink()
        except PermissionError:
            os.chmod(path, stat.S_IWRITE)
            path.unlink()
    return size


def ask(question: str, default: bool = False) -> bool:
    suffix = "[Y/n]" if default else "[y/N]"
    try:
        answer = input(f"{question} {suffix} ").strip().lower()
    except EOFError:
        return False
    if not answer:
        return default
    return answer in ("y", "yes", "是", "好")


def model_home() -> Path:
    configured = os.environ.get("MINERU_HOME")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".mineru"


def model_dir() -> Path:
    return model_home() / "models"


def cache_dirs() -> list[Path]:
    home = Path.home()
    return [
        home / ".cache" / "modelscope",
        home / ".cache" / "huggingface" / "hub",
    ]


def kit_env() -> dict:
    env = os.environ.copy()
    venv = find_venv()
    if venv is not None:
        env["PATH"] = str(venv_python(venv).parent) + os.pathsep + env.get("PATH", "")
        env["VIRTUAL_ENV"] = str(venv)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["MINERU_MODEL_VLM_ENGINE"] = VLM_ENGINE
    env["MINERU_MODEL_SMALL_BACKEND"] = SMALL_BACKEND
    return env


def pkg_version(name: str) -> str | None:
    venv = find_venv()
    if venv is None:
        return None
    code = f"import importlib.metadata as m;print(m.version({name!r}))"
    rc, out = run([venv_python(venv), "-c", code], capture=True)
    return out.strip().splitlines()[-1] if rc == 0 and out.strip() else None


def latest_pypi_version() -> str | None:
    try:
        with urllib.request.urlopen(PYPI_JSON, timeout=15) as resp:
            data = json.load(resp)
        return data["info"]["version"]
    except Exception:
        return None


def torch_report() -> tuple[str | None, bool]:
    venv = find_venv()
    if venv is None:
        return None, False
    code = (
        "import torch;"
        "print('TORCH=' + torch.__version__);"
        "print('CUDA=' + ('1' if torch.cuda.is_available() else '0'))"
    )
    rc, out = run([venv_python(venv), "-c", code], capture=True)
    if rc != 0:
        return None, False
    version = None
    cuda = False
    for row in out.splitlines():
        row = row.strip()
        if row.startswith("TORCH="):
            version = row.split("=", 1)[1]
        elif row.startswith("CUDA="):
            cuda = row.split("=", 1)[1] == "1"
    return version, cuda


def has_nvidia_gpu() -> bool:
    return shutil.which("nvidia-smi") is not None


def detect_base_python() -> tuple[list[str], str] | tuple[None, None]:
    candidates: list[list[str]] = []
    for version in ("3.12", "3.11", "3.10"):
        candidates.append(["py", f"-{version}"])
    candidates.append(["python"])
    for cmd in candidates:
        rc, out = run(cmd + ["-c", "import sys;print(sys.executable)"], capture=True)
        if rc != 0 or not out.strip():
            continue
        rc2, out2 = run(
            cmd + ["-c", "import sys;print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
            capture=True,
        )
        if rc2 == 0 and out2.strip():
            return cmd, out2.strip().splitlines()[-1]
    return None, None


# --------------------------------------------------------------------------
# 安装 / 更新基础件
# --------------------------------------------------------------------------
def ensure_venv(dry: bool) -> Path | None:
    venv = find_venv()
    if venv is not None:
        ok(f"虚拟环境：{venv}")
        return venv

    base_cmd, version = detect_base_python()
    if base_cmd is None:
        fail("未找到 Python 3.10+。请先安装 Python 3.12（安装时勾选 Add python.exe to PATH）。")
        return None

    target = APP_DIR / ".venv"
    info(f"创建虚拟环境：{target}  (Python {version})")
    if dry:
        return None

    uv = shutil.which("uv")
    rc = 1
    if uv:
        rc, _ = run([uv, "venv", "--system-site-packages", "--python", version, str(target)])
        if rc != 0:
            rc, _ = run([uv, "venv", "--system-site-packages", str(target)])
    if rc != 0:
        rc, _ = run([*base_cmd, "-m", "venv", "--system-site-packages", str(target)])

    if rc != 0 or not (target / "Scripts" / "python.exe").is_file():
        fail("虚拟环境创建失败。")
        return None
    ok(f"虚拟环境已创建：{target}")
    return target


def pip_install(packages: list[str], *, upgrade: bool, dry: bool, index: str | None = None,
                extra_indexes: list[str] | None = None) -> int:
    venv = find_venv()
    if venv is None:
        return 1
    uv = shutil.which("uv")
    if uv:
        cmd = [uv, "pip", "install", "--python", str(venv_python(venv))]
        if upgrade:
            cmd.append("--upgrade")
        if index:
            cmd += ["--index-url", index]
        if extra_indexes:
            cmd.append("--index-strategy")
            cmd.append("unsafe-best-match")
            for extra in extra_indexes:
                cmd += ["--extra-index-url", extra]
    else:
        cmd = [str(venv_python(venv)), "-m", "pip", "install"]
        if upgrade:
            cmd.append("--upgrade")
        if index:
            cmd += ["-i", index]
        for extra in extra_indexes or []:
            cmd += ["--extra-index-url", extra]
    cmd += packages
    return run(cmd, dry=dry)[0]


def pip_install_with_fallback(packages: list[str], *, upgrade: bool, dry: bool) -> bool:
    rc = pip_install(packages, upgrade=upgrade, dry=dry, index=ALIYUN_INDEX)
    if rc != 0 and not dry:
        warn("阿里云镜像失败，改用官方 PyPI 重试……")
        rc = pip_install(packages, upgrade=upgrade, dry=dry)
    return rc == 0


def install_cuda_torch(dry: bool) -> bool:
    if not has_nvidia_gpu():
        info("未检测到 NVIDIA 显卡，跳过 CUDA 版 torch（CPU 版即可运行）。")
        return True
    for tag, url in TORCH_INDEXES:
        info(f"安装 CUDA 版 torch（{tag}）……")
        rc = pip_install(["torch", "torchvision"], upgrade=True, dry=dry, extra_indexes=[url])
        if rc == 0:
            version, cuda = torch_report()
            if dry or cuda:
                ok(f"torch：{version}（CUDA {'可用' if cuda else '未知/演练'}）")
                return True
            warn(f"{tag} 安装后仍无法使用 CUDA，尝试下一个版本。")
    warn("CUDA 版 torch 安装失败，可继续使用 CPU/llama.cpp 模式。")
    return False


def download_models(source: str, tier: str, dry: bool) -> bool:
    venv = find_venv()
    if venv is None:
        return False
    info(f"下载/更新模型（tier={tier}, engine={VLM_ENGINE}, source={source}）……")
    cmd = [
        mineru_kit(venv), "models", "download",
        "--tier", tier, "--vlm-engine", VLM_ENGINE, "--source", source,
    ]
    return run(cmd, env=kit_env(), dry=dry)[0] == 0


def verify_models(tier: str, dry: bool) -> bool:
    venv = find_venv()
    if venv is None:
        return False
    cmd = [mineru_kit(venv), "models", "verify", "--tier", tier, "--vlm-engine", VLM_ENGINE]
    rc, out = run(cmd, env=kit_env(), dry=dry, capture=True)
    if dry:
        print(f"    > {' '.join(str(part) for part in cmd)}")
        return True
    for row in out.splitlines():
        row = row.strip()
        if row and ("正常" in row or "ok" in row.lower() or "缺少" in row or "missing" in row.lower()):
            print(f"    {row}")
    return rc == 0


def refresh_models(source: str, tier: str, dry: bool) -> bool:
    """下载/更新模型；ModelScope 偶尔首次请求超时，这里自动重试。"""
    if dry:
        download_models(source, tier, True)
        return True
    for attempt in range(1, 4):
        if download_models(source, tier, False):
            return True
        if attempt < 3:
            warn(f"模型源连接失败（第 {attempt}/3 次），5 秒后重试……")
            time.sleep(5)
    return False


# --------------------------------------------------------------------------
# 命令：status
# --------------------------------------------------------------------------
def cmd_status(_args) -> int:
    title("MinerU 环境状态")
    print(f"项目目录 : {APP_DIR}")

    venv = find_venv()
    if venv is None:
        warn("未找到虚拟环境（请运行 一键安装.bat）")
    else:
        rc, out = run([venv_python(venv), "-c", "import sys;print(sys.version.split()[0])"], capture=True)
        pyver = out.strip().splitlines()[-1] if rc == 0 and out.strip() else "?"
        ok(f"虚拟环境 : {venv}  (Python {pyver})")
        print(f"虚拟环境大小 : {human(dir_size(venv))}")

        mineru = pkg_version("mineru")
        latest = latest_pypi_version()
        if mineru:
            if latest is None:
                tail = "  (无法查询最新版本)"
            elif latest == mineru:
                tail = "  (已是最新)"
            else:
                tail = f"  (最新 {latest}，可运行 一键更新.bat)"
            ok(f"MinerU   : {mineru}{tail}")
        else:
            warn("MinerU 未安装")

        torch_ver, cuda_ok = torch_report()
        if torch_ver:
            ok(f"torch    : {torch_ver}  (CUDA {'可用' if cuda_ok else '不可用'})")
        else:
            warn("torch 未安装（模型可能无法加载）")

    title("模型")
    models = model_dir()
    print(f"模型目录 : {models}")
    if not models.is_dir():
        warn("模型尚未下载（运行 一键安装.bat 或 一键更新.bat）")
    else:
        total = 0
        for child in sorted(models.iterdir()):
            if not child.is_dir() or child.name.startswith("."):
                continue
            size = dir_size(child)
            total += size
            tag = "使用中" if child.name in KEEP_REPOS else "未使用"
            other = "" if child.name in KNOWN_REPOS else "  (未知仓库)"
            print(f"  - {child.name:<34} {human(size):>10}  {tag}{other}")
        print(f"  合计：{human(total)}")
        if find_venv() is not None and mineru_kit().is_file():
            info("模型校验：")
            verify_models(TIER, dry=False)

    title("磁盘")
    for letter in ("C:", "D:"):
        try:
            usage = shutil.disk_usage(f"{letter}\\")
            print(f"  {letter} 剩余 {human(usage.free)} / 共 {human(usage.total)}")
        except Exception:
            pass
    return 0


# --------------------------------------------------------------------------
# 命令：install
# --------------------------------------------------------------------------
def cmd_install(args) -> int:
    title("MinerU 一键安装")
    if args.dry_run:
        info("演练模式：只打印将要执行的命令，不做任何修改。")

    venv = ensure_venv(args.dry_run)
    if venv is None and not args.dry_run:
        return 1
    if venv is None and args.dry_run:
        print("    > uv pip install \"mineru[torch]\" customtkinter")
        print("    > uv pip install torch torchvision --extra-index-url https://download.pytorch.org/whl/cu132")
        print(f"    > mineru-kit models download --tier {args.tier} --vlm-engine {VLM_ENGINE} --source {args.source}")
        return 0

    mineru = pkg_version("mineru")
    if mineru and not args.force:
        ok(f"检测到已安装 MinerU {mineru}，跳过软件安装（加 --force 可重装）。")
        if not pkg_version("customtkinter"):
            info("缺少 customtkinter，自动补装……")
            if not pip_install_with_fallback(["customtkinter"], upgrade=False, dry=args.dry_run):
                warn("customtkinter 安装失败，界面可能无法启动。")
    else:
        packages = MINERU_PACKAGES if mineru else MINERU_FRESH_PACKAGES
        info("安装 MinerU + customtkinter（首次约需 1–2 GB 下载）……")
        if not pip_install_with_fallback(packages, upgrade=True, dry=args.dry_run):
            fail("软件安装失败。请检查网络，或稍后运行 一键更新.bat 重试。")
            return 1
        ok("软件安装完成。")

    torch_ver, cuda_ok = torch_report()
    if torch_ver is None:
        info("未检测到 torch，开始安装……")
        install_cuda_torch(args.dry_run)
    elif has_nvidia_gpu() and not cuda_ok:
        warn(f"当前 torch {torch_ver} 无法使用 CUDA，尝试修复……")
        install_cuda_torch(args.dry_run)
    else:
        ok(f"torch：{torch_ver}（CUDA {'可用' if cuda_ok else '不可用'}）")

    if args.no_models:
        info("按参数跳过模型下载。")
    else:
        updated = refresh_models(args.source, args.tier, args.dry_run)
        verified = verify_models(args.tier, args.dry_run)
        if updated and verified:
            ok("模型已就绪。")
        elif verified:
            warn("模型更新失败（网络问题），现有模型校验通过，仍可正常解析。")
        else:
            warn("模型不可用，请检查网络后重新运行 一键安装.bat。")
            return 1

    print()
    ok("安装流程结束。双击 启动MinerU控制台.bat 即可开始解析。")
    return 0


# --------------------------------------------------------------------------
# 命令：update
# --------------------------------------------------------------------------
def cmd_update(args) -> int:
    title("MinerU 一键更新")
    if args.dry_run:
        info("演练模式：只打印将要执行的命令，不做任何修改。")

    venv = find_venv()
    if venv is None:
        fail("未找到虚拟环境，请先运行 一键安装.bat。")
        return 1

    before = pkg_version("mineru")
    latest = latest_pypi_version()
    print(f"  当前 MinerU：{before or '未安装'}")
    print(f"  PyPI 最新  ：{latest or '查询失败'}")
    torch_before = torch_report()

    if args.skip_software:
        info("按参数跳过软件更新。")
    else:
        info("更新 MinerU / customtkinter（不会改动 CUDA 版 torch）……")
        if not pip_install_with_fallback(MINERU_PACKAGES, upgrade=True, dry=args.dry_run):
            fail("软件更新失败。")
            return 1
        after = pkg_version("mineru")
        if before and after and before != after:
            ok(f"MinerU 已升级：{before} -> {after}")
        elif after:
            ok(f"MinerU 版本：{after}（已是最新）")
        else:
            warn("无法读取更新后的 MinerU 版本。")

    torch_after = torch_report()
    if torch_before[0] != torch_after[0] or (torch_before[1] and not torch_after[1]):
        warn(f"torch 发生变化：{torch_before[0]} -> {torch_after[0]}")
        if has_nvidia_gpu():
            install_cuda_torch(args.dry_run)

    if args.skip_models:
        info("按参数跳过模型更新。")
    else:
        updated = refresh_models(args.source, args.tier, args.dry_run)
        verified = verify_models(args.tier, args.dry_run)
        if updated and verified:
            ok("模型已更新到最新并校验通过。")
        elif verified:
            warn("无法连接模型源，已保留现有模型（校验通过，可正常解析）。")
        else:
            fail("模型更新失败且本地校验不通过，请检查网络后重试。")
            return 1

    if args.prune:
        freed = prune_models(args.dry_run)
        if freed:
            ok(f"已清理未使用模型，释放 {human(freed)}。")

    print()
    ok("更新完成。重新启动控制台后生效。")
    return 0


# --------------------------------------------------------------------------
# 模型清理
# --------------------------------------------------------------------------
def prune_models(dry: bool) -> int:
    models = model_dir()
    if not models.is_dir():
        return 0
    freed = 0
    for child in sorted(models.iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if child.name in KEEP_REPOS:
            continue
        size = dir_size(child)
        info(f"删除未使用模型：{child.name}（{human(size)}）")
        if not dry:
            freed += remove_path(child)
    return freed


# --------------------------------------------------------------------------
# 命令：clean
# --------------------------------------------------------------------------
def uv_cache_dir() -> Path | None:
    uv = shutil.which("uv")
    if not uv:
        return None
    rc, out = run([uv, "cache", "dir"], capture=True)
    if rc != 0 or not out.strip():
        return None
    return Path(out.strip().splitlines()[-1])


def cmd_clean(args) -> int:
    title("MinerU 一键清理")
    if args.dry_run:
        info("演练模式：只列出将删除的内容。")

    targets: list[tuple[str, Path]] = []
    models = model_dir()
    if models.is_dir():
        for child in sorted(models.iterdir()):
            if child.is_dir() and not child.name.startswith(".") and child.name not in KEEP_REPOS:
                targets.append((f"旧模型 {child.name}", child))

    for cache in cache_dirs():
        if cache.exists() and dir_size(cache) > 0:
            targets.append((f"下载缓存 {cache.name}", cache))

    logs = model_home() / "logs"
    if logs.exists():
        targets.append(("MinerU 日志", logs))

    for pattern in ("__pycache__", "*.bak", "_selftest*", "_tmp_*"):
        for path in APP_DIR.glob(pattern):
            targets.append((f"项目临时文件 {path.name}", path))

    uv_cache = uv_cache_dir() if args.uv_cache else None
    total = sum(dir_size(path) for _label, path in targets)
    if uv_cache is not None and uv_cache.exists():
        total += dir_size(uv_cache)

    if not targets and not (uv_cache is not None and uv_cache.exists()):
        ok("没有需要清理的内容，环境已经很干净。")
        return 0

    print()
    for label, path in targets:
        print(f"  - {label:<40} {human(dir_size(path)):>10}")
    if uv_cache is not None and uv_cache.exists():
        print(f"  - {'uv 缓存 ' + str(uv_cache):<40} {human(dir_size(uv_cache)):>10}")
    print(f"  合计可释放：{human(total)}")

    if not args.yes and not args.dry_run and not ask("确认删除以上内容？"):
        info("已取消。")
        return 0

    freed = 0
    for label, path in targets:
        if args.dry_run:
            continue
        info(f"删除：{label}")
        freed += remove_path(path)

    if uv_cache is not None and not args.dry_run:
        info("清空 uv 缓存……")
        uv = shutil.which("uv")
        if uv and run([uv, "cache", "clean"], capture=True)[0] == 0:
            freed += dir_size(uv_cache)

    print()
    if args.dry_run:
        ok(f"演练完成：确认后将释放 {human(total)}。")
    else:
        ok(f"清理完成，释放 {human(freed)}。")
    return 0


# --------------------------------------------------------------------------
# 命令：uninstall
# --------------------------------------------------------------------------
def stop_running_mineru() -> None:
    ps = shutil.which("powershell") or shutil.which("pwsh")
    if not ps:
        return
    pattern = "mineru_launcher\\.py|mineru-kit|mineru-api|mineru-gradio|mineru-models-download"
    script = (
        "Get-CimInstance Win32_Process | "
        f"Where-Object {{ $_.CommandLine -match '{pattern}' }} | "
        "ForEach-Object { try { Stop-Process -Id $_.ProcessId -Force -ErrorAction Stop; "
        "'stopped ' + $_.ProcessId } catch {} }"
    )
    info("检查并关闭正在运行的 MinerU 进程……")
    _rc, out = run([ps, "-NoProfile", "-Command", script], capture=True)
    for row in (out or "").splitlines():
        if row.strip().startswith("stopped"):
            print(f"    {row.strip()}")


def cmd_uninstall(args) -> int:
    title("MinerU 一键卸载")

    venv = find_venv()
    running_in_venv = venv is not None and Path(sys.executable).resolve().is_relative_to(venv.resolve())
    if running_in_venv:
        fail("当前解释器就在虚拟环境里，无法删除自身。请双击 一键卸载.bat 运行。")
        return 1

    targets: list[tuple[str, Path]] = []
    if venv is not None:
        targets.append(("虚拟环境", venv))
    for cache in cache_dirs():
        if cache.exists() and dir_size(cache) > 0:
            targets.append((f"下载缓存 {cache.name}", cache))
    if not args.keep_models and model_home().exists():
        targets.append(("模型与配置 ~/.mineru", model_home()))
    if GUI_CONFIG.exists():
        targets.append(("控制台配置", GUI_CONFIG))
    for pattern in ("__pycache__", "*.bak"):
        for path in APP_DIR.glob(pattern):
            targets.append((f"临时文件 {path.name}", path))

    if not targets:
        ok("没有可卸载的内容。")
        return 0

    total = sum(dir_size(path) for _label, path in targets)
    print()
    for label, path in targets:
        print(f"  - {label:<40} {human(dir_size(path)):>10}")
    print(f"  合计释放：{human(total)}")
    print()
    warn("该操作不可恢复（解析结果文件不会删除）。")
    if not args.yes and not ask("确认卸载 MinerU 控制台环境？", default=False):
        info("已取消。")
        return 0

    if args.dry_run:
        info("演练模式：未做任何修改。")
        return 0

    stop_running_mineru()

    freed = 0
    for label, path in targets:
        info(f"删除：{label}")
        freed += remove_path(path)

    print()
    ok(f"卸载完成，释放 {human(freed)}。")
    info(f"如需彻底删除，可手动删除目录：{APP_DIR}")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mineru_toolkit.py",
        description="MinerU 控制台：一键安装 / 更新 / 清理 / 卸载",
    )
    parser.add_argument("command", choices=["status", "install", "update", "clean", "uninstall"])
    parser.add_argument("--source", default="modelscope", choices=["auto", "modelscope", "huggingface"],
                        help="模型来源，默认 modelscope（国内较快）")
    parser.add_argument("--tier", default=TIER, choices=["basic", "standard"],
                        help="模型档位，默认 standard（含 VLM）")
    parser.add_argument("--no-models", action="store_true", help="安装时跳过模型下载")
    parser.add_argument("--force", action="store_true", help="安装时强制重装软件包")
    parser.add_argument("--skip-software", action="store_true", help="更新时跳过软件包")
    parser.add_argument("--skip-models", action="store_true", help="更新时跳过模型")
    parser.add_argument("--prune", action="store_true", help="更新后删除未使用模型")
    parser.add_argument("--keep-models", action="store_true", help="卸载时保留模型")
    parser.add_argument("--uv-cache", action="store_true", help="清理时同时清空 uv 缓存")
    parser.add_argument("--dry-run", action="store_true", help="只打印计划，不执行")
    parser.add_argument("-y", "--yes", action="store_true", help="跳过确认")
    return parser


def main() -> int:
    _configure_stdout()
    args = build_parser().parse_args()
    handlers = {
        "status": cmd_status,
        "install": cmd_install,
        "update": cmd_update,
        "clean": cmd_clean,
        "uninstall": cmd_uninstall,
    }
    try:
        return handlers[args.command](args)
    except KeyboardInterrupt:
        print()
        warn("已中断。")
        return 130


if __name__ == "__main__":
    sys.exit(main())
