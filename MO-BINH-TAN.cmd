@echo off
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONDONTWRITEBYTECODE=1
python -X utf8 -c "import fastapi,uvicorn,multipart,pypdf,docx,openpyxl,win32crypt" 2>nul
if errorlevel 1 (
 echo Kiem tra Python 3.12 va thu vien. Xem HUONG-DAN.md
 pause
 exit /b 1
)
python -X utf8 run.py
if errorlevel 1 pause
