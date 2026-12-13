@echo off
setlocal
chcp 65001 >nul

rem Portable root is the directory containing this launcher; no fixed drive letter.
rem Keep all mutable application and Klei data under the USB Data directory.
rem Launcher resolves the USB drive dynamically on every computer.
for %%I in ("%~dp0.") do set "PORTABLE_ROOT=%%~fI"
set "DSTCAMP_PORTABLE=1"
set "DSTCAMP_PORTABLE_HOME=%PORTABLE_ROOT%\Data"

set "DSTCAMP_EXE=%PORTABLE_ROOT%\DSTCamp\DSTCamp.exe"
if not exist "%DSTCAMP_EXE%" (
  echo [错误] 找不到 "%DSTCAMP_EXE%"
  echo 请确认目录结构为：U盘根目录\DSTCamp\DSTCamp.exe
  pause
  exit /b 1
)

if not exist "%DSTCAMP_PORTABLE_HOME%\DSTCamp" mkdir "%DSTCAMP_PORTABLE_HOME%\DSTCamp"
if not exist "%DSTCAMP_PORTABLE_HOME%\Klei\DoNotStarveTogether" mkdir "%DSTCAMP_PORTABLE_HOME%\Klei\DoNotStarveTogether"

echo 正在启动 DSTCamp 便携版...
echo 程序数据：%DSTCAMP_PORTABLE_HOME%\DSTCamp
echo 游戏存档：%DSTCAMP_PORTABLE_HOME%\Klei\DoNotStarveTogether
echo Steam 客户端仍使用当前电脑已安装的版本。
start "" /D "%PORTABLE_ROOT%\DSTCamp" "%DSTCAMP_EXE%"
endlocal
