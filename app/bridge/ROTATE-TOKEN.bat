@echo off
setlocal DisableDelayedExpansion
title Rotate Oliver Bridge Token
set "P=%~dp0"
if "%P%"=="%P:!=%" goto pathok
echo Move this folder to a plain path with no exclamation mark then run again.
pause
exit /b 1
:pathok
cd /d "%P%"
py -3 app\bridge.py --rotate-token
pause
