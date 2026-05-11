@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d %~dp0

where python >nul 2>nul
if errorlevel 1 (
  echo Python 3 tidak ditemukan. Install Python 3.10+ dulu.
  exit /b 1
)

if not exist .venv (
  python -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt
if not exist .venv\.playwright-installed (
  python -m playwright install chromium
  mkdir .venv\.playwright-installed
)

if "%~1"=="" (
  echo Usage:
  echo   run.bat scrape --url "https://www.tiktok.com/@user/video/123" --max-comments 100
  echo   run.bat batch --input examples/urls.txt --output-dir output/videos
  echo   run.bat web --host 127.0.0.1 --port 5000
  echo   run.bat restart-server --host 127.0.0.1 --port 5001
  exit /b 0
)

if /I "%~1"=="restart-server" goto restart_server

python -m tiktok_comment_scraper %*
exit /b %errorlevel%

:restart_server
shift
set "SERVER_HOST=127.0.0.1"
set "SERVER_PORT=5001"
set "WEB_ARGS="

:parse_restart_args
if "%~1"=="" goto start_restarted_server
set "ARG=%~1"
if /I "%ARG%"=="--host" (
  set "SERVER_HOST=%~2"
  shift
  shift
  goto parse_restart_args
)
if /I "!ARG:~0,7!"=="--host=" (
  set "SERVER_HOST=!ARG:~7!"
  shift
  goto parse_restart_args
)
if /I "%ARG%"=="--port" (
  set "SERVER_PORT=%~2"
  shift
  shift
  goto parse_restart_args
)
if /I "!ARG:~0,7!"=="--port=" (
  set "SERVER_PORT=!ARG:~7!"
  shift
  goto parse_restart_args
)
set "WEB_ARGS=!WEB_ARGS! %1"
shift
goto parse_restart_args

:start_restarted_server
echo Restart server Flask di http://%SERVER_HOST%:%SERVER_PORT%
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":%SERVER_PORT% .*LISTENING"') do (
  echo Menghentikan proses di port %SERVER_PORT%: %%P
  taskkill /PID %%P /F >nul 2>nul
)
python -m tiktok_comment_scraper web --host "%SERVER_HOST%" --port "%SERVER_PORT%" %WEB_ARGS%
exit /b %errorlevel%
