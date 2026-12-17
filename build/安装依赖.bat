@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0.."
echo [*] 创建虚拟环境 .venv ...
python -m venv .venv
if errorlevel 1 goto :fail

echo [*] 安装运行依赖（国内网络慢时可加 -i https://pypi.tuna.tsinghua.edu.cn/simple）...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto :fail

echo [*] 生成默认占位资源（若已存在会覆盖）...
.venv\Scripts\python.exe tools\generate_placeholder_assets.py
if errorlevel 1 goto :fail

echo [*] 运行自检 ...
.venv\Scripts\python.exe tools\smoke_test.py
if errorlevel 1 goto :fail

echo.
echo [OK] 开发环境就绪，运行：.venv\Scripts\python.exe main.py
echo      或直接双击 build\运行宠物.bat
goto :eof

:fail
echo [X] 安装失败，请检查上方错误信息
exit /b 1
