@echo off
chcp 65001 >nul
title Telefon Kontrol Merkezi
cd /d "%~dp0"

python --version >nul 2>nul
if errorlevel 1 (
    echo Python bulunamadi.
    choice /c EH /m "Python simdi kurulsun mu (winget)"
    if errorlevel 2 goto :son
    winget install --id Python.Python.3.12 -e --accept-source-agreements --accept-package-agreements
    echo.
    echo Python kuruldu. Bu pencereyi kapatip baslat.bat'i tekrar calistirin.
    goto :son
)

python telefon_kontrol.py %*
if errorlevel 1 goto :son
exit /b 0

:son
echo.
pause
