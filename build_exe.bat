@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ========================================================
echo   SmartStretch — Windows PyInstaller Build (--onedir)
echo ========================================================
echo.

REM Lokale .venv bevorzugen, falls vorhanden
if exist ".venv\Scripts\python.exe" (
    set "PY=.venv\Scripts\python.exe"
) else if exist "venv\Scripts\python.exe" (
    set "PY=venv\Scripts\python.exe"
) else (
    set "PY=python"
)

echo [1/4] Verwende Python: %PY%
"%PY%" --version
if errorlevel 1 (
    echo.
    echo [FEHLER] Python wurde nicht gefunden. Bitte Python / .venv pruefen.
    pause
    exit /b 1
)

echo.
echo [2/4] Pruefe PyInstaller...
"%PY%" -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo PyInstaller ist noch nicht installiert — installiere jetzt...
    "%PY%" -m pip install --upgrade pyinstaller
    if errorlevel 1 (
        echo.
        echo [FEHLER] PyInstaller konnte nicht installiert werden.
        pause
        exit /b 1
    )
)

echo.
echo [3/4] Pruefe App-Icon (assets\smartstretch.ico)...
if not exist "assets\smartstretch.ico" (
    if exist "make_icon.py" (
        "%PY%" make_icon.py
        if errorlevel 1 (
            echo [WARNUNG] Icon konnte nicht erzeugt werden — baue ohne Icon weiter.
        )
    )
) else (
    echo Icon vorhanden: assets\smartstretch.ico
)

echo.
echo [4/4] Raeume alte Build-Reste auf und starte PyInstaller...
taskkill /f /im SmartStretch.exe >nul 2>&1
for %%D in ("build" "dist\SmartStretch") do (
    if exist %%D (
        attrib -r -h -s "%%~D\*.*" /s /d >nul 2>&1
        rmdir /s /q %%D >nul 2>&1
        if exist %%D (
            timeout /t 2 /nobreak >nul
            rmdir /s /q %%D >nul 2>&1
        )
    )
)
echo (Das dauert beim ersten Mal ca. 1-3 Minuten.)
echo.
"%PY%" -m PyInstaller --noconfirm --clean SmartStretch.spec
if errorlevel 1 (
    echo.
    echo ========================================================
    echo   [FEHLER] Build fehlgeschlagen! Siehe Ausgabe oben.
    echo ========================================================
    pause
    exit /b 1
)

echo.
echo ========================================================
echo   FERTIG! Deine ausfuehrbare App liegt hier:
echo   dist\SmartStretch\SmartStretch.exe
echo.
echo   Tipp: Zum Weitergeben den kompletten Ordner
echo         "dist\SmartStretch" als ZIP packen.
echo ========================================================
echo.
pause