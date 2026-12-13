@echo off
setlocal
chcp 65001 >nul
set "PORTABLE_ROOT=%~dp0"
set "DSTCAMP_PORTABLE=1"
set "DSTCAMP_PORTABLE_HOME=%PORTABLE_ROOT%Data"

if exist "%PORTABLE_ROOT%DSTCamp\DSTCamp.exe" (
  set "DSTCAMP_DIR=%PORTABLE_ROOT%DSTCamp"
  set "DSTCAMP_EXE=%PORTABLE_ROOT%DSTCamp\DSTCamp.exe"
) else if exist "%PORTABLE_ROOT%Programs\DSTCamp\DSTCamp.exe" (
  set "DSTCAMP_DIR=%PORTABLE_ROOT%Programs\DSTCamp"
  set "DSTCAMP_EXE=%PORTABLE_ROOT%Programs\DSTCamp\DSTCamp.exe"
) else (
  echo [错误] 找不到 DSTCamp.exe。
  echo 请将此启动器放在U盘根目录，并确认 DSTCamp.exe 位于 DSTCamp 或 Programs\DSTCamp 文件夹。
  pause
  exit /b 1
)

if not exist "%DSTCAMP_PORTABLE_HOME%" mkdir "%DSTCAMP_PORTABLE_HOME%"
echo 正在以U盘便携模式启动 DSTCamp...
echo 设置与缓存：%DSTCAMP_PORTABLE_HOME%\DSTCamp
echo Klei存档：%DSTCAMP_PORTABLE_HOME%\Klei\DoNotStarveTogether
start "" /D "%DSTCAMP_DIR%" "%DSTCAMP_EXE%"
endlocal
