@echo off
REM Launch the Medium Phone Android emulator for Keel mobile development.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch-emulator.ps1" %*
exit /b %ERRORLEVEL%
