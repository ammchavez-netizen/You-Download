@echo off
setlocal EnableExtensions
REM ======================================================================
REM  Builds You-Download into a single Windows program: dist\YouDownload.exe
REM
REM    build.bat               build YouDownload.exe
REM    build.bat --with-tools  also copy ffmpeg.exe, ffprobe.exe, deno.exe (and
REM                            FFmpeg's DLLs) from your PATH into dist\ so the
REM                            dist folder works on PCs without them installed
REM
REM  Re-run this whenever YouTube downloads stop working: it always installs
REM  the latest yt-dlp before building.
REM ======================================================================

cd /d "%~dp0"
set "VENV=.venv-build"
set "APP_NAME=YouDownload"
set "WITH_TOOLS=0"
if /i "%~1"=="--with-tools" set "WITH_TOOLS=1"

echo.
echo === You-Download: building %APP_NAME%.exe ===
echo.

REM ---- Find Python -------------------------------------------------------
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
    where python >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo [ERROR] Python was not found. Install Python 3.10+ from python.org
    echo         and tick "Add python.exe to PATH" during setup.
    goto :fail
)

REM ---- Create a clean build environment ----------------------------------
if not exist "%VENV%\Scripts\python.exe" (
    echo Creating build environment in %VENV% ...
    %PY% -m venv "%VENV%"
    if errorlevel 1 goto :fail
)
set "VPY=%VENV%\Scripts\python.exe"

echo Installing / updating PySide6, yt-dlp and PyInstaller ...
"%VPY%" -m pip install --upgrade pip --quiet
if errorlevel 1 goto :fail
"%VPY%" -m pip install --upgrade -r requirements.txt --quiet
if errorlevel 1 goto :fail

REM ---- Build ---------------------------------------------------------------
REM  The exe may be open from a previous build; it can't be replaced while running.
tasklist /fi "imagename eq %APP_NAME%.exe" 2>nul | find /i "%APP_NAME%.exe" >nul
if not errorlevel 1 (
    echo [ERROR] %APP_NAME%.exe is running. Close it and run build.bat again.
    goto :fail
)

echo Building %APP_NAME%.exe (this takes a minute or two) ...
"%VPY%" -m PyInstaller ^
    --noconfirm --clean ^
    --onefile --windowed ^
    --name "%APP_NAME%" ^
    --specpath build ^
    --icon "%cd%\icon.ico" ^
    --add-data "%cd%\icon.ico;." ^
    --collect-all yt_dlp ^
    --collect-all yt_dlp_ejs ^
    --log-level WARN ^
    "%cd%\you_download_app.py"
if errorlevel 1 goto :fail

REM ---- Optional: copy FFmpeg / Deno next to the exe ------------------------
if "%WITH_TOOLS%"=="1" call :copy_tools

echo.
echo === Done! ===
echo Your app is here: "%cd%\dist\%APP_NAME%.exe"
echo.
echo The app needs FFmpeg and Deno. It finds them on your PATH, or in the
echo same folder as the exe. Use "build.bat --with-tools" to copy them there
echo so the dist folder can be moved to another PC.
echo.
pause
exit /b 0

:copy_tools
echo Copying FFmpeg and Deno into dist\ ...
for %%T in (ffmpeg.exe ffprobe.exe deno.exe) do call :copy_one %%T
exit /b 0

:copy_one
set "TOOL_PATH="
for /f "delims=" %%P in ('where %1 2^>nul') do if not defined TOOL_PATH set "TOOL_PATH=%%P"
if not defined TOOL_PATH (
    echo    [warning] %1 not found on PATH - skipped
    exit /b 0
)
copy /y "%TOOL_PATH%" "dist\" >nul
echo    copied %TOOL_PATH%
REM  The "shared" FFmpeg build needs its DLLs (avcodec, avformat, ...) beside it.
for %%D in ("%TOOL_PATH%") do set "TOOL_DIR=%%~dpD"
if /i not "%1"=="deno.exe" if exist "%TOOL_DIR%*.dll" (
    copy /y "%TOOL_DIR%*.dll" "dist\" >nul
    echo    copied FFmpeg DLLs from %TOOL_DIR%
)
exit /b 0

:fail
echo.
echo *** Build failed. See the messages above. ***
echo.
pause
exit /b 1
