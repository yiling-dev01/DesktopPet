@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0.."
echo ============================================
echo   桌面小宠物 - PyInstaller 打包
echo ============================================

rem 优先使用项目内虚拟环境，否则使用系统 Python
set "PY=python"
if exist "%CD%\.venv\Scripts\python.exe" set "PY=%CD%\.venv\Scripts\python.exe"

"%PY%" -c "import PySide6" 2>nul
if errorlevel 1 (
  echo [!] 未检测到 PySide6，请先运行 build\安装依赖.bat
  goto :fail
)

"%PY%" -c "import PyInstaller" 2>nul
if errorlevel 1 (
  echo [*] 正在安装 PyInstaller ...
  "%PY%" -m pip install pyinstaller
  if errorlevel 1 goto :fail
)

echo [*] 正在打包 ...
"%PY%" -m PyInstaller --noconfirm --clean build\DesktopPet.spec
if errorlevel 1 goto :fail

rem 在 exe 同级再放一份可直接替换的资源目录
if not exist "dist\DesktopPet\resources" mkdir "dist\DesktopPet\resources"
xcopy /E /Y /I /Q "resources" "dist\DesktopPet\resources" >nul

echo.
echo [OK] 绿色版已生成: dist\DesktopPet\DesktopPet.exe
echo      接下来可用 Inno Setup 编译 build\installer.iss 生成安装包
goto :eof

:fail
echo.
echo [X] 打包失败，请检查上方错误信息
exit /b 1
