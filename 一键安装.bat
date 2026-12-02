@echo off
chcp 65001 >nul
setlocal
title MinerU 一键安装
call :find_python
if not defined PY_CMD (
    echo [!] 未找到 Python 3.10 及以上版本。
    echo     请先安装 Python 3.12，安装时勾选 "Add python.exe to PATH"。
    echo.
    pause
    exit /b 1
)
%PY_CMD% "%~dp0mineru_toolkit.py" install %*
echo.
pause
exit /b 0

:find_python
set "PY_CMD="
for %%V in (3.12 3.11 3.10) do (
    if not defined PY_CMD (
        py -%%V -c "import sys" >nul 2>&1
        if not errorlevel 1 set "PY_CMD=py -%%V"
    )
)
if not defined PY_CMD (
    python -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PY_CMD=python"
)
exit /b 0
