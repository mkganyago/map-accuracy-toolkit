@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul || (echo Install Python 3.11 or later first. & pause & exit /b 1)
where npm >nul 2>nul || (echo Install Node.js 22 LTS first. & pause & exit /b 1)
cd backend
if not exist .venv\Scripts\python.exe py -m venv .venv
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
cd ..\frontend
call npm install
if errorlevel 1 goto failed
cd ..
start "Map Accuracy - Python" /D "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000"
start "Map Accuracy - React" /D "%~dp0frontend" cmd /k "npm run dev"
echo Open http://127.0.0.1:5173 when Vite shows its local address.
echo Keep both server windows open.
pause
exit /b 0
:failed
echo Setup failed. Check the error above and your internet connection.
pause
exit /b 1
