@echo off
rem Зупинка демонстраційного тунелю KAF_PROJECT (подвійний клік)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0STOP_DEMO.ps1" %*
pause
