@echo off
chcp 65001 >nul
echo ========================================================
echo  MinerU ^& GGUF 便携启动器 [自愈增强版]
echo ========================================================
echo.

set "BASE_DIR=%~dp0"
if "%BASE_DIR:~-1%"=="\" set "BASE_DIR=%BASE_DIR:~0,-1%"

echo [1] 开启全局共享 [提取全局CUDA以节省空间]
echo [2] 纯净隔离模式 [完全切断外部依赖]
set /p USE_GLOBAL="请选择模式 [输入 1 或 2 回车]: "

if "%USE_GLOBAL%"=="1" (
    :: 使用正则匹配，兼容 "= false" / "=false" / " = false" 等多种格式
    :: 使用 -Encoding UTF8 避免编码问题（原文件为 UTF-8）
    powershell -Command ^
        "$f = '%BASE_DIR%\pyvenv.cfg';" ^
        "$c = Get-Content $f -Raw -Encoding UTF8;" ^
        "$c = $c -replace '(?m)^(\s*include-system-site-packages\s*=\s*)(.+)', '${1}true';" ^
        "[System.IO.File]::WriteAllText($f, $c, [System.Text.UTF8Encoding]::new($false))"
    echo [+] 已切换: 全局共享模式
    "%BASE_DIR%\Scripts\python.exe" -c "import torch, os, shutil; lib = os.path.join(os.path.dirname(torch.__file__), 'lib'); target = r'%BASE_DIR%\bin'; os.makedirs(target, exist_ok=True); dlls = [f for f in os.listdir(lib) if f.startswith(('cudart', 'cublas', 'cusparse')) and f.endswith('.dll')]; [shutil.copy(os.path.join(lib, d), target) for d in dlls]; print(f'[+] 成功提取 {len(dlls)} 个 CUDA 核心驱动')" 2>nul
) else (
    powershell -Command ^
        "$f = '%BASE_DIR%\pyvenv.cfg';" ^
        "$c = Get-Content $f -Raw -Encoding UTF8;" ^
        "$c = $c -replace '(?m)^(\s*include-system-site-packages\s*=\s*)(.+)', '${1}false';" ^
        "[System.IO.File]::WriteAllText($f, $c, [System.Text.UTF8Encoding]::new($false))"
    echo [+] 已切换: 纯净隔离模式
)

echo.
echo [*] 正在挂载环境...
call "%BASE_DIR%\Scripts\activate.bat"

echo [*] 正在进行 GUI 依赖自检...
python -c "import customtkinter" 2>nul
if errorlevel 1 (
    echo [!] 发现缺失 customtkinter 库，正在自动补齐...
    pip install customtkinter
)

echo [*] 正在启动控制台...
python "%BASE_DIR%\mineru_launcher.py"