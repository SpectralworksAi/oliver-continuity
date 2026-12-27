@echo off
setlocal EnableDelayedExpansion
title Oliver Open Source v0.1.0-candidate
set "HERE=%~dp0"
echo %HERE% | findstr /C:"!" >nul
if not errorlevel 1 goto badpath
if exist "%HERE%app\START-OLIVER-ONE.exe" goto runexe
goto runpy
:runexe
start "" "%HERE%app\START-OLIVER-ONE.exe"
echo Oliver starting. Look for the big golden O.
pause
exit /b 0
:runpy
where py >nul 2>nul
if not errorlevel 1 goto usepy
where python >nul 2>nul
if not errorlevel 1 goto usepython
echo Python 3 was not found. Install Python 3 from python.org, then run this again.
pause
exit /b 1
:usepy
start "" py -3 "%HERE%app\app\oliver_one.py"
echo Oliver starting. Look for the big golden O.
pause
exit /b 0
:usepython
start "" python "%HERE%app\app\oliver_one.py"
echo Oliver starting. Look for the big golden O.
pause
exit /b 0
:badpath
echo Move this folder to a plain path with no exclamation mark, then run again.
pause
exit /b 1
