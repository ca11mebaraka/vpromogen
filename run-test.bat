@echo off
setlocal
cd /d "%~dp0"
if not exist "logs" mkdir logs
if not exist ".venv\Scripts\python.exe" (
  echo Сначала выполните prepare_env.bat
  exit /b 1
)
call .\.venv\Scripts\activate.bat
python main.py --config config.json --test-mode --log-file logs\run-test.log
set ERR=%ERRORLEVEL%
endlocal
exit /b %ERR%
