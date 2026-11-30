@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-fonts.ps1" %*
exit /b %ERRORLEVEL%
