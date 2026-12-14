@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (echo Run start.bat first & pause & exit /b 1)
.venv\Scripts\python -m pip install pyinstaller
.venv\Scripts\pyinstaller --noconfirm LumenMesh.spec || (pause & exit /b 1)
echo.
echo Done: dist\LumenMesh.exe (single file)
pause
