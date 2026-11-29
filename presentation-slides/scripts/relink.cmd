@echo off
setlocal
call "%~dp0render.cmd" relink %*
exit /b %ERRORLEVEL%
