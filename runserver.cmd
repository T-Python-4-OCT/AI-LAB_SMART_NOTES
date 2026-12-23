@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PY=venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Missing venv. Follow the Windows setup in README.md first.
    pause
    exit /b 1
)
"%PY%" NotesApp\manage.py migrate --noinput
if errorlevel 1 goto failed
if "%~1"=="" (
    "%PY%" -u NotesApp\manage.py startnotes
) else (
    "%PY%" -u NotesApp\manage.py runserver %*
)
if errorlevel 1 goto failed
exit /b 0
:failed
echo Could not start Smart Notes. Check the error above.
pause
exit /b 1
