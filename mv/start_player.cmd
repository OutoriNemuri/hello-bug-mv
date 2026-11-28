@echo off
setlocal
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 (
  echo.
  echo  [x] 未找到 Node.js。
  echo      请先安装 Node.js: https://nodejs.org/
  echo      或在本目录运行: python -m http.server 8000
  echo      然后打开: http://127.0.0.1:8000/
  echo.
  pause
  exit /b 1
)
node serve.mjs %*
if errorlevel 1 pause
