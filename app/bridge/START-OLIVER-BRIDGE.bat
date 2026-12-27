@echo off
setlocal DisableDelayedExpansion
title Oliver Bridge Tailscale v3.1
set "P=%~dp0"
if "%P%"=="%P:!=%" goto pathok
echo Move this folder to a plain path with no exclamation mark then run again.
pause
exit /b 1
:pathok
cd /d "%P%"
set "PY="
py -3 --version >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY goto run
python --version >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY goto run
echo Python was not found on this PC.
echo Install Python from python.org then double-click START again.
echo Tick Add python.exe to PATH during install.
pause
exit /b 1
:run
echo Oliver Bridge v3.1 starting on port 8795.
echo Close the old bridge window first if it is still open.
echo If Windows Firewall asks, click Allow access for Private networks.
echo Leave this window open while Muse works. Ctrl+C stops it.
%PY% app\bridge.py
echo.
echo Oliver Bridge stopped.
pause
