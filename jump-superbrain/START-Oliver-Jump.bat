@echo off
title Oliver Jump Superbrain v0.2
cd /d "%~dp0"
set "HERE=%~dp0"
echo %HERE% | findstr /C:"!" >nul
if not errorlevel 1 goto plainpath
where py >nul 2>nul
if not errorlevel 1 goto usepy
where python >nul 2>nul
if not errorlevel 1 goto usepython
echo Python 3 was not found on this PC.
echo Install Python 3 from python.org, tick Add to PATH, then run this again.
pause
exit /b 1
:plainpath
echo This folder path contains an exclamation mark.
echo Move the Oliver-Jump-Superbrain-v0.2 folder to Desktop and run again.
pause
exit /b 1
:usepy
py -3 oliver_jump.py
goto end
:usepython
python oliver_jump.py
:end
if errorlevel 1 pause
