@echo off
chcp 65001 >nul
echo ========================================================
echo  MinerU ^& GGUF Portable Launcher [Self-Healing Enhanced]
echo ========================================================
echo.

:: Determine the base directory of this script
set "BASE_DIR=%~dp0"
if "%BASE_DIR:~-1%"=="\" set "BASE_DIR=%BASE_DIR:~0,-1%"

:: Prompt user to select environment mode (Simplified to avoid CMD parsing errors)
echo [1] Global Shared Mode
echo [2] Pure Isolated Mode
set /p USE_GLOBAL="Select mode [1 or 2]: "

if "%USE_GLOBAL%"=="1" (
    echo [+] Switching to: Global Shared Mode...
    :: Use Python to safely modify pyvenv.cfg
    "%BASE_DIR%\Scripts\python.exe" -c "import re, sys; p=sys.argv[1]; c=open(p,'r',encoding='utf-8').read(); c=re.sub(r'(?m)^(\s*include-system-site-packages\s*=\s*)(.+)', r'\g<1>true', c); open(p,'w',encoding='utf-8').write(c)" "%BASE_DIR%\pyvenv.cfg"
    
    :: Extract core CUDA DLLs from torch to the local bin directory
    "%BASE_DIR%\Scripts\python.exe" -c "import torch, os, shutil; lib = os.path.join(os.path.dirname(torch.__file__), 'lib'); target = r'%BASE_DIR%\bin'; os.makedirs(target, exist_ok=True); dlls = [f for f in os.listdir(lib) if f.startswith(('cudart', 'cublas', 'cusparse')) and f.endswith('.dll')]; [shutil.copy(os.path.join(lib, d), target) for d in dlls]; print(f'[+] Successfully extracted {len(dlls)} core CUDA drivers')" 2>nul
) else (
    echo [+] Switching to: Pure Isolated Mode...
    :: Use Python to safely modify pyvenv.cfg
    "%BASE_DIR%\Scripts\python.exe" -c "import re, sys; p=sys.argv[1]; c=open(p,'r',encoding='utf-8').read(); c=re.sub(r'(?m)^(\s*include-system-site-packages\s*=\s*)(.+)', r'\g<1>false', c); open(p,'w',encoding='utf-8').write(c)" "%BASE_DIR%\pyvenv.cfg"
)

echo.
echo [*] Activating virtual environment...
call "%BASE_DIR%\Scripts\activate.bat"

echo [*] Running GUI dependency check...
python -c "import customtkinter" 2>nul
if errorlevel 1 (
    echo [!] Missing dependency detected: customtkinter. Auto-installing...
    pip install customtkinter
)

echo [*] Launching application interface...
python "%BASE_DIR%\mineru_launcher_en.py"