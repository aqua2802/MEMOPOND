@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 어항 시안을 여는 중이에요. 이 창을 닫으면 시안 서버도 꺼져요.
start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:8799/aquarium-concept.html"
python -m http.server 8799 --bind 127.0.0.1
