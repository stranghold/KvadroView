@echo off
echo Остановка старого сервера...
taskkill /F /IM python.exe 2>nul
timeout /t 2 >nul

echo Запуск веб-сервера...
python start_web.py









