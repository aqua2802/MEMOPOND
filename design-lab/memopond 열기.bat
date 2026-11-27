@echo off
chcp 65001 >nul
rem memopond 시안을 로컬 주소(localhost)로 엽니다.
rem 탐색기로 html을 직접 열면(file://) 크롬이 클립보드 허용을 기억하지 못해 매번 다시 물어요.
rem 이 파일로 열면 처음 한 번만 허용하면 계속 기억해요. 끝낼 때는 작게 뜬 서버 창을 닫으면 돼요.
cd /d "%~dp0"
start "memopond 서버" /min python -m http.server 8799
timeout /t 1 /nobreak >nul
start "" "http://localhost:8799/pond-dot.html"
