@echo off
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (
  python make_pdf.py
) else (
  py make_pdf.py
)
