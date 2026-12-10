@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================
echo   WhatsStatusBot v1.15.1 - Compilar o .exe
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo ERRO: Python nao encontrado. Instale o Python e marque "Add to PATH".
    pause
    exit /b 1
)

echo [1/4] A criar ambiente limpo (.venv)...
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 ( echo ERRO ao criar .venv & pause & exit /b 1 )

echo [2/4] A instalar dependencias...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 ( echo ERRO ao instalar dependencias & pause & exit /b 1 )

echo [3/4] A compilar com PyInstaller...
".venv\Scripts\python.exe" -m PyInstaller ^
    --noconfirm --clean ^
    --onedir --windowed ^
    --name WhatsStatusBot ^
    --icon assets\icon.ico ^
    --version-file version_info.txt ^
    --add-data "assets;assets" ^
    --collect-all customtkinter ^
    --collect-all pywinauto ^
    --hidden-import win32timezone ^
    --hidden-import win32com.shell.shell ^
    --hidden-import pythoncom ^
    --hidden-import win32crypt ^
    --exclude-module numpy ^
    --exclude-module cv2 ^
    app.py
if errorlevel 1 ( echo ERRO na compilacao & pause & exit /b 1 )

set "OUT=dist\WhatsStatusBot"
if not exist "%OUT%\_internal\base_library.zip" (
    echo ERRO: base_library.zip em falta - a compilacao ficou incompleta.
    pause
    exit /b 1
)

echo [4/4] A copiar configuracao e pastas...
copy /y config.json "%OUT%\config.json" >nul
copy /y README.txt "%OUT%\README.txt" >nul
for %%D in (Conteudos\Fixo Conteudos\Aleatorios Publicados Logs Templates) do (
    if not exist "%OUT%\%%D" mkdir "%OUT%\%%D"
)

echo.
echo ============================================
echo   CONCLUIDO: %OUT%\WhatsStatusBot.exe
echo ============================================
echo Para distribuir: comprima a pasta INTEIRA "%OUT%" (incluindo _internal).
echo.
pause
