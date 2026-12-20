@echo off
setlocal
pushd "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -B -X utf8 "launch.py" retry
set "RESULT=%ERRORLEVEL%"
popd
if not "%RESULT%"=="0" (pause) else if not "retry"=="demo" pause
exit /b %RESULT%
