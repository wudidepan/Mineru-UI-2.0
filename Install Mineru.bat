@echo off
:: 设置控制台为 UTF-8 编码以正常显示中文
chcp 65001 >nul
:: 开启延迟环境变量扩展，以便在 if 语句块中动态更新变量
setlocal enabledelayedexpansion

:: 解决跨盘符时 uv 提示无法创建硬链接的警告
set UV_LINK_MODE=copy

:: ==========================================
:: 第一部分：配置并创建虚拟环境
:: ==========================================
echo [EN] Do you allow the virtual environment to read global packages? (y/n)
echo [ZH] 是否允许虚拟环境读取全局包？(y/n)
set /p ALLOW_GLOBAL="> "

:: 切换到脚本所在目录
cd /d "%~dp0"

if /i "!ALLOW_GLOBAL!"=="y" (
    echo [EN] Creating virtual environment with --system-site-packages...
    :: 使用 ^ 转义括号，防止破坏 if 语句块结构
    echo [ZH] 正在当前目录创建虚拟环境 ^(附带 --system-site-packages^)...
    :: python -m venv --system-site-packages venv
    uv venv --system-site-packages
) else (
    echo [EN] Creating virtual environment...
    echo [ZH] 正在当前目录创建虚拟环境...
    :: python -m venv venv
    uv venv
)

echo [EN] Activating virtual environment...
echo [ZH] 正在激活虚拟环境...
call venv\Scripts\activate


:: ==========================================
:: 第二部分：安装基础依赖、Mineru 及 customtkinter
:: ==========================================
echo.
echo [EN] Are you located in Mainland China? (y/n)
echo [ZH] 您是否位于中国大陆？(y/n)
set /p IN_CHINA="> "

echo.
if /i "!IN_CHINA!"=="y" (
    echo [EN] Using Aliyun mirror for installation...
    echo [ZH] 正在使用阿里云镜像源执行安装...
    python -m pip install --upgrade pip -i https://mirrors.aliyun.com/pypi/simple
    python -m pip install uv -i https://mirrors.aliyun.com/pypi/simple
    uv pip install -U "mineru[all]" customtkinter -i https://mirrors.aliyun.com/pypi/simple
) else (
    echo [EN] Using default source for installation...
    echo [ZH] 正在使用默认源执行安装...
    python -m pip install --upgrade pip
    python -m pip install uv
    uv pip install -U "mineru[all]" customtkinter
)


:: ==========================================
:: 第三部分：询问是否安装 Torch CUDA 版本
:: ==========================================
echo.
echo [EN] Do you want to install the Torch CUDA accelerated version? (y/n)
echo [ZH] 是否需要安装 torch CUDA 加速版？(y/n)
set /p INSTALL_CUDA="> "

if /i not "!INSTALL_CUDA!"=="y" (
    echo [EN] Installation finished. Exiting...
    echo [ZH] 安装结束，即将退出...
    pause
    exit /b
)

:: 选择 CUDA 版本
echo.
echo [EN] Which CUDA version do you want to install? (Enter 1 for cu126, 2 for cu132)
echo [ZH] 请选择要安装的 CUDA 版本？(输入 1 选择 cu126, 输入 2 选择 cu132)
set /p CUDA_VER="> "

if "!CUDA_VER!"=="1" (
    set CU_SUFFIX=cu126
) else if "!CUDA_VER!"=="2" (
    set CU_SUFFIX=cu132
) else (
    echo [EN] Invalid input. Exiting...
    echo [ZH] 无效输入，即将退出...
    pause
    exit /b
)

:: 设置镜像源链接与附加参数
:: 【核心修改】：路径修正为 pytorch-wheels，并准备了全局的阿里云镜像用于补齐基础依赖
if /i "!IN_CHINA!"=="y" (
    set TORCH_URL_1=https://mirrors.nju.edu.cn/pytorch-wheels/!CU_SUFFIX!
    set TORCH_URL_2=https://mirrors.aliyun.com/pytorch-wheels/!CU_SUFFIX!
    set BASE_ARGS=-i https://mirrors.aliyun.com/pypi/simple
) else (
    set TORCH_URL_1=https://download.pytorch.org/whl/!CU_SUFFIX!
    set TORCH_URL_2=
    set BASE_ARGS=
)


:: ==========================================
:: 第四部分：卸载原有 Torch 并使用 uv 高速重装
:: ==========================================
echo.
echo [EN] Uninstalling previously installed PyTorch packages...
echo [ZH] 正在卸载之前安装的 PyTorch 相关包...
uv pip uninstall torch torchvision torchaudio

echo.
echo [EN] Installing PyTorch CUDA version using uv...
echo [ZH] 正在使用 uv 安装 PyTorch CUDA 版...
:: 【核心修改】：使用 --find-links (-f) 暴力抓取网页内的 whl 文件，不再请求 API 接口，规避 429 报错
uv pip install torch torchvision torchaudio --find-links !TORCH_URL_1! !BASE_ARGS!

:: 检查第一步安装是否失败
if !ERRORLEVEL! NEQ 0 (
    if /i "!IN_CHINA!"=="y" (
        echo.
        echo [EN] First mirror failed, trying the second mirror...
        echo [ZH] 第一个镜像源下载失败，尝试第二个镜像源...
        uv pip install torch torchvision torchaudio --find-links !TORCH_URL_2! !BASE_ARGS!
        
        if !ERRORLEVEL! NEQ 0 (
            goto LOCAL_INSTALL
        )
    ) else (
        goto LOCAL_INSTALL
    )
)

echo.
echo [EN] Installation completed successfully!
echo [ZH] 安装成功！
pause
exit /b

:: ==========================================
:: 第五部分：本地安装包 Fallback
:: ==========================================
:LOCAL_INSTALL
echo.
echo [EN] Download failed!
echo [ZH] 下载失败！
echo [EN] Please enter the local path of the installation package (e.g., H:\Mineru\torch-2.1.0+cu118-cp310-cp310-win_amd64.whl)
echo [ZH] 请输入安装包的本地位置（例如 H:\Mineru\torch-2.1.0+cu118-cp310-cp310-win_amd64.whl）
set /p LOCAL_WHL="> "

if not "!LOCAL_WHL!"=="" (
    echo [EN] Installing from local package using uv...
    echo [ZH] 正在使用 uv 从本地包安装...
    uv pip install "!LOCAL_WHL!"
) else (
    echo [EN] No path entered. Exiting...
    echo [ZH] 未输入路径，即将退出...
)

pause
exit /b