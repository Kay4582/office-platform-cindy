@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if not defined PYTHONUTF8 set "PYTHONUTF8=1"
if not defined PYTHONIOENCODING set "PYTHONIOENCODING=utf-8"
set "OPC_PY="
where py >nul 2>nul
if %errorlevel%==0 set "OPC_PY=py -3"
if defined OPC_PY goto :run
where python >nul 2>nul
if %errorlevel%==0 set "OPC_PY=python"
if defined OPC_PY goto :run
echo [错误] 未找到 Python 3，请先安装 Python 3 并加入 PATH。
if not defined OPC_LAUNCHER_NOPAUSE pause
exit /b 1
:run
%OPC_PY% "%~dp0opc_launcher.py" %*
set "OPC_RC=%ERRORLEVEL%"
if not "%OPC_RC%"=="0" (
  echo.
  echo 启动未成功，请查看上面的提示。
  if not defined OPC_LAUNCHER_NOPAUSE pause
)
exit /b %OPC_RC%
