@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

if not defined UFB_VENV_DIR set "UFB_VENV_DIR=%LOCALAPPDATA%\UFB\venv"

echo ========================================
echo   Universal Father Bot Launcher
echo ========================================

echo [1/4] Looking for Python...
set "PYTHON_CMD="

if exist "%UFB_VENV_DIR%\Scripts\python.exe" (
    set "PYTHON_CMD=%UFB_VENV_DIR%\Scripts\python.exe"
    goto :python_found
)

if exist ".venv\Scripts\python.exe" (
    set "PYTHON_CMD=%CD%\.venv\Scripts\python.exe"
    goto :python_found
)

call :try_candidate "py.exe"
if defined PYTHON_CMD goto :python_found

call :try_candidate "python.exe"
if defined PYTHON_CMD goto :python_found

for /f "usebackq delims=" %%P in (`powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference='SilentlyContinue';" ^
    "$roots=@($env:LocalAppData+'\Programs\Python',$env:ProgramFiles,$env:'ProgramFiles(x86)',$PWD.Path+'\portable_python',$PWD.Path);" ^
    "$files=@(); foreach($r in $roots){ if($r -and (Test-Path $r)){ $files += Get-ChildItem -Path $r -Filter python.exe -File -Recurse -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName }};" ^
    "$files | Sort-Object -Unique | ForEach-Object { $_ }"`) do (
    call :try_candidate "%%P"
    if defined PYTHON_CMD goto :python_found
)

echo.
echo Python was not found. Trying to install Python automatically with winget...
where winget >nul 2>&1
if errorlevel 1 goto :manual_help

winget install --id Python.Python.3.12 -e --source winget --scope user --accept-package-agreements --accept-source-agreements

echo.
echo Re-checking Python after installation...
call :try_candidate "py.exe"
if defined PYTHON_CMD goto :python_found
call :try_candidate "python.exe"
if defined PYTHON_CMD goto :python_found

:manual_help
echo.
echo [ERROR] Python is still not available.
echo.
echo Manual options:
echo   1. Install Python 3.12 from Microsoft Store or python.org
echo   2. Or put portable Python into this folder:
echo      %CD%\portable_python\
echo.
echo After that run start_universal_bot.bat again.
pause
exit /b 1

:python_found
echo Found Python:
echo   %PYTHON_CMD%
echo Using venv path:
echo   %UFB_VENV_DIR%
echo.
echo [2/4] Starting bootstrap launcher...
"%PYTHON_CMD%" launcher.py
set "EXITCODE=%ERRORLEVEL%"
echo.
if not "%EXITCODE%"=="0" (
    echo [ERROR] Launcher finished with code %EXITCODE%.
) else (
    echo [OK] Launcher finished successfully.
)
pause
exit /b %EXITCODE%

:try_candidate
set "CANDIDATE=%~1"
if not defined CANDIDATE exit /b 0
"%CANDIDATE%" -V >nul 2>&1
if errorlevel 1 exit /b 0
set "PYTHON_CMD=%CANDIDATE%"
exit /b 0
