@echo off
setlocal
set "PROJECT_DIR=%~dp0"
set "VENV_PYTHON=%PROJECT_DIR%..\.venv\Scripts\python.exe"

cd /d "%PROJECT_DIR%"

if exist "%VENV_PYTHON%" (
    "%VENV_PYTHON%" -m streamlit run dashboard.py
) else (
    python -m streamlit run dashboard.py
)

endlocal
