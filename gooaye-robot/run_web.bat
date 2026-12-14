@echo off
rem Windows：雙擊或在命令提示字元執行 run_web.bat （可先 set ANTHROPIC_API_KEY=sk-ant-...）
cd /d "%~dp0"
python web\server.py
pause
