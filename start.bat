@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Virtual environment not found. Follow "Getting started" in README.md first.
  pause
  exit /b 1
)
rem Open the browser once the server answers
start "" /b powershell -NoProfile -Command "for($i=0;$i -lt 60;$i++){try{Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8000/api/health|Out-Null;Start-Process http://127.0.0.1:8000;break}catch{Start-Sleep 1}}"
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
