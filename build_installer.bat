@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "APP_VER=0.5"
set "DIST_DIR=dist\SmartStretch"
set "REL_DIR=release"
set "ZIP_FILE=%REL_DIR%\SmartStretch_%APP_VER%_Portable_Win64.zip"

echo ========================================================
echo   SmartStretch %APP_VER% — Release Builder (ZIP + Installer)
echo ========================================================
echo.

if /I "%~1"=="--rebuild" (
    echo [0/3] --rebuild aktiv: Baue SmartStretch.exe zuerst neu...
    call "%~dp0build_exe.bat"
    if errorlevel 1 exit /b 1
) else if not exist "%DIST_DIR%\SmartStretch.exe" (
    echo [0/3] %DIST_DIR%\SmartStretch.exe fehlt — baue zuerst die .exe...
    call "%~dp0build_exe.bat"
    if errorlevel 1 exit /b 1
)

if not exist "%REL_DIR%" mkdir "%REL_DIR%"

echo [1/3] Erstelle Portable-ZIP (%ZIP_FILE%)...
if exist "%ZIP_FILE%" del /f /q "%ZIP_FILE%" >nul 2>&1
timeout /t 2 /nobreak >nul
tar -a -c -f "%ZIP_FILE%" -C "dist" "SmartStretch"
if errorlevel 1 (
    echo [WARNUNG] Portable-ZIP konnte nicht erstellt werden.
) else (
    echo OK: %ZIP_FILE%
)

echo.
echo [2/3] Suche Inno Setup 6 (ISCC.exe)...
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC (
    for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do set "ISCC=%%I"
)

if not defined ISCC (
    echo.
    echo [HINWEIS] Inno Setup 6 wurde nicht gefunden.
    echo Zum Installieren einfach folgenden Befehl im Terminal ausfuehren:
    echo   winget install JRSoftware.InnoSetup
    echo Danach build_installer.bat erneut starten.
    echo.
    echo Die Portable-ZIP wurde bereits erstellt: %ZIP_FILE%
    pause
    exit /b 0
)

echo Gefunden: %ISCC%
echo.
echo [3/3] Kompiliere Windows-Installer (installer\SmartStretch.iss)...
"%ISCC%" "installer\SmartStretch.iss"
if errorlevel 1 (
    echo.
    echo [FEHLER] Inno Setup Build fehlgeschlagen!
    pause
    exit /b 1
)

echo.
echo ========================================================
echo   RELEASE FERTIG! Dateien im Ordner "%REL_DIR%":
echo ========================================================
dir /b "%REL_DIR%"
echo.
pause