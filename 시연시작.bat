@echo off
rem Double-click: fresh demo pond + sample data + remote. (Your own data: start-demo.ps1 without options)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-demo.ps1" -Demo %*
