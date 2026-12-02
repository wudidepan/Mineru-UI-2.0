@echo off
chcp 65001 >nul
setlocal
title MinerU 控制台

echo ========================================================
echo  MinerU ^& GGUF 便携启动器 [4.x 适配版]
echo ========================================================
echo.

set "BASE_DIR=%~dp0"
if "%BASE_DIR:~-1%"=="\" set "BASE_DIR=%BASE_DIR:~0,-1%"

rem ==========================================================
rem  自动定位虚拟环境
rem  支持三种布局：bat 放在 venv 根目录内 / 放在 .venv 同级 / 放在 venv 子目录
rem ==========================================================
set "VENV_DIR="
if exist "%BASE_DIR%\Scripts\python.exe" set "VENV_DIR=%BASE_DIR%"
if not defined VENV_DIR if exist "%BASE_DIR%\.venv\Scripts\python.exe" set "VENV_DIR=%BASE_DIR%\.venv"
if not defined VENV_DIR if exist "%BASE_DIR%\venv\Scripts\python.exe" set "VENV_DIR=%BASE_DIR%\venv"

if not defined VENV_DIR (
    echo [!] 未找到 Python 虚拟环境。
    echo     请先双击运行 "一键安装.bat" 完成安装，
    echo     或确认以下任一文件存在：
    echo       %BASE_DIR%\Scripts\python.exe
    echo       %BASE_DIR%\.venv\Scripts\python.exe
    echo       %BASE_DIR%\venv\Scripts\python.exe
    echo.
    pause
    exit /b 1
)

set "PY=%VENV_DIR%\Scripts\python.exe"
rem 关键：把 venv 的 Scripts 放到 PATH 最前面，mineru / mineru-kit 才能被找到
set "PATH=%VENV_DIR%\Scripts;%PATH%"
set "VIRTUAL_ENV=%VENV_DIR%"

echo [*] 虚拟环境: %VENV_DIR%
echo [*] 解释器  : %PY%

if not exist "%VENV_DIR%\Scripts\mineru-kit.exe" (
    echo.
    echo [!] 虚拟环境里没有找到 MinerU 命令行工具 mineru-kit.exe。
    echo     请先运行 "一键安装.bat" 安装 MinerU，再启动本控制台。
    echo.
    pause
    exit /b 1
)
echo.

echo [1] 开启全局共享 [提取全局CUDA以节省空间]
echo [2] 纯净隔离模式 [完全切断外部依赖]
set /p USE_GLOBAL="请选择模式 [输入 1 或 2 回车]: "

if "%USE_GLOBAL%"=="1" (
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
        "$f = '%VENV_DIR%\pyvenv.cfg';" ^
        "if (-not (Test-Path -LiteralPath $f)) { Write-Host '[!] 未找到 pyvenv.cfg，跳过切换'; exit 1 };" ^
        "$c = Get-Content -LiteralPath $f -Raw -Encoding UTF8;" ^
        "if ($c -notmatch '(?m)^\s*include-system-site-packages\s*=') { $c = $c.TrimEnd() + \"`r`ninclude-system-site-packages = true`r`n\" }" ^
        "else { $c = $c -replace '(?m)^(\s*include-system-site-packages\s*=\s*).*$', '${1}true' };" ^
        "[System.IO.File]::WriteAllText($f, $c, [System.Text.UTF8Encoding]::new($false))"
    if errorlevel 1 (
        echo [!] 切换全局共享模式失败（pyvenv.cfg 未修改）。
    ) else (
        echo [+] 已切换: 全局共享模式
    )
    "%PY%" -c "import torch, os, shutil, sys; lib = os.path.join(os.path.dirname(torch.__file__), 'lib'); target = os.path.join(sys.argv[1], 'bin'); os.makedirs(target, exist_ok=True); dlls = [f for f in os.listdir(lib) if f.startswith(('cudart', 'cublas', 'cusparse')) and f.endswith('.dll')]; [shutil.copy(os.path.join(lib, d), target) for d in dlls]; print('[+] 成功提取 %d 个 CUDA 核心驱动' % len(dlls))" "%VENV_DIR%" 2>nul
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
        "$f = '%VENV_DIR%\pyvenv.cfg';" ^
        "if (-not (Test-Path -LiteralPath $f)) { Write-Host '[!] 未找到 pyvenv.cfg，跳过切换'; exit 1 };" ^
        "$c = Get-Content -LiteralPath $f -Raw -Encoding UTF8;" ^
        "if ($c -notmatch '(?m)^\s*include-system-site-packages\s*=') { $c = $c.TrimEnd() + \"`r`ninclude-system-site-packages = false`r`n\" }" ^
        "else { $c = $c -replace '(?m)^(\s*include-system-site-packages\s*=\s*).*$', '${1}false' };" ^
        "[System.IO.File]::WriteAllText($f, $c, [System.Text.UTF8Encoding]::new($false))"
    if errorlevel 1 (
        echo [!] 切换纯净隔离模式失败（pyvenv.cfg 未修改）。
    ) else (
        echo [+] 已切换: 纯净隔离模式
    )
)

echo.
echo [*] 正在挂载环境...
echo [*] 正在进行 GUI 依赖自检...
"%PY%" -c "import customtkinter" 2>nul
if errorlevel 1 (
    echo [!] 发现缺失 customtkinter 库，正在自动补齐...
    "%PY%" -m pip install customtkinter
)

echo [*] 正在启动控制台...
"%PY%" "%BASE_DIR%\mineru_launcher.py"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
    echo.
    echo [!] 控制台异常退出，返回码: %RC%
    pause
)
endlocal
