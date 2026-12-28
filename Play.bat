@echo off
rem Starts Hamster Heist: a small web server on this computer, and the game in your browser. Close this window to stop it.
cd /d "%~dp0"
where py >nul 2>nul && (
  py -3 serve.py --open
  goto end
)
for /d %%p in ("%LocalAppData%\Programs\Python\Python3*") do if exist "%%p\python.exe" (
  "%%p\python.exe" serve.py --open
  goto end
)
python serve.py --open
:end
if errorlevel 1 pause
