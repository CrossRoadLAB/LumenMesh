@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (echo Run start.bat first & pause & exit /b 1)
.venv\Scripts\python -m pip install -r requirements.txt pyinstaller || (pause & exit /b 1)

echo.
echo == 1/2  Installer (needs Inno Setup: https://jrsoftware.org/isdl.php) ==
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
set LUMEN_ONEDIR=1
.venv\Scripts\pyinstaller --noconfirm LumenMesh.spec || (pause & exit /b 1)
set LUMEN_ONEDIR=
for /f "usebackq delims=" %%v in (`.venv\Scripts\python -c "import json;print(json.load(open('lumenmesh/build.json'))['version'])"`) do set VER=%%v
if exist "%ISCC%" (
  "%ISCC%" /DAppVersion=%VER% packaging\LumenMesh.iss || (pause & exit /b 1)
) else (
  echo Inno Setup not found: skipping the installer.
)

echo.
echo == 2/2  Portable single file ==
.venv\Scripts\pyinstaller --noconfirm LumenMesh.spec || (pause & exit /b 1)
move /y dist\LumenMesh.exe dist\LumenMesh-portable-windows-x64.exe >nul

echo.
echo Done:
if exist dist\LumenMesh-Setup-windows-x64.exe echo   dist\LumenMesh-Setup-windows-x64.exe   (installer)
echo   dist\LumenMesh-portable-windows-x64.exe   (single file)
pause
