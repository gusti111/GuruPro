@echo off
REM ============================================================
REM  Launcher GuruPro - Menjalankan Backend Lokal + Aplikasi
REM ============================================================
cd /d "%~dp0"

REM Pilih interpreter Python (prioritaskan venv proyek jika ada)
set PYTHON_EXE=python
if exist ".venv\Scripts\python.exe" set PYTHON_EXE=.venv\Scripts\python.exe

echo [1/2] Menjalankan backend API lokal di http://127.0.0.1:8080/api ...
start "GuruPro Backend" cmd /c "%PYTHON_EXE% run_backend.py"

REM Beri waktu server siap
timeout /t 3 /nobreak >nul

echo [2/2] Menjalankan aplikasi desktop GuruPro ...
%PYTHON_EXE% main.py