@echo off
if not exist "%LOCALAPPDATA%\BinhTanAI\first-login.txt" (
 echo Vui long khoi dong MO-BINH-TAN.cmd truoc.
 pause
 exit /b 1
)
notepad.exe "%LOCALAPPDATA%\BinhTanAI\first-login.txt"
