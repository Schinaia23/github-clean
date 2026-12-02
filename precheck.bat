@echo off
REM Run precheck.py on Windows from the project root.
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 goto :python
where py >nul 2>nul
if %errorlevel%==0 goto :py
echo Python 3 not found. Install it from https://www.python.org/downloads/ and check "Add to PATH".
exit /b 1

:python
python builder\precheck.py %*
goto :result

:py
py -3 builder\precheck.py %*

:result
set "DVFORGE_PRECHECK_EXIT=%errorlevel%"
if not "%DVFORGE_PRECHECK_EXIT%"=="0" (
    echo.
    echo Some tools are missing. See hints above.
)
exit /b %DVFORGE_PRECHECK_EXIT%
