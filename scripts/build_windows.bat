@echo off
cd /d "%~dp0\.."
echo === VietAIReader — Windows Build ===
echo.

:: ── Pre-flight checks ─────────────────────────────────────────────────────────
node --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Node.js not found. Install from nodejs.org
    pause & exit /b 1
)

python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Install Python 3.11+ from python.org
    pause & exit /b 1
)

:: ── Python venv + deps ────────────────────────────────────────────────────────
if not exist venv (
    echo Creating Python virtual environment...
    python -m venv venv
)
call venv\Scripts\activate

echo Installing Python dependencies...
pip install -r requirements.txt

:: ── Models ────────────────────────────────────────────────────────────────────
if not exist models\deepdoc\det.onnx (
    echo Downloading models...
    python scripts\download_models.py
)

:: ── Stage 1: Python sidecar ───────────────────────────────────────────────────
echo.
echo [1/2] Building Python sidecar...
venv\Scripts\pyinstaller sidecar.spec --noconfirm

echo Copying models into sidecar...
xcopy models dist\sidecar\models\ /E /I /Y

:: ── Stage 2: Electron app ─────────────────────────────────────────────────────
echo.
echo [2/2] Building Electron app...
npm install
npm run build

echo.
echo === Build complete ===
echo Output: release\VietAIReader*.exe
echo.
pause
