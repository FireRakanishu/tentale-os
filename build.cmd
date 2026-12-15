@echo off
setlocal
cd /d "%~dp0" || goto fail
if exist ".venv\Scripts\python.exe" goto install
py -3.12 -m venv .venv || python -m venv .venv || goto fail

:install
set "PYTHON=.venv\Scripts\python.exe"
"%PYTHON%" -m pip install -r requirements.txt "pyinstaller==6.22.3" || goto fail
"%PYTHON%" -m unittest discover -s tests -v || goto fail
"%PYTHON%" -m PyInstaller --clean --noconfirm --onefile --windowed --add-data "tentale/pendulum:tentale/pendulum" --add-data "tentale/ui/dreams/clocks.png:tentale/ui/dreams" --add-data "tentale/ui/dreams/meadow.png:tentale/ui/dreams" --add-data "tentale/ui/dreams/courtyard.png:tentale/ui/dreams" --name TENTALE-OS tentale_os.py || goto fail
echo.
echo Ready: "%CD%\dist\TENTALE-OS.exe"
echo Exit TENTALE OS via the tray before replacing your existing EXE.
pause
exit /b 0

:fail
echo.
echo Build failed. Check the messages above. Use 64-bit Python 3.12.
pause
exit /b 1
