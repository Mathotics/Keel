@echo off
REM Build a signed Keel Android release APK. The version comes from the git tag.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build-android.ps1" %*
exit /b %ERRORLEVEL%
