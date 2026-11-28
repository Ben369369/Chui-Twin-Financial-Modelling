@echo off
rem Daily data job for Windows Task Scheduler. Runs from the repo root wherever it lives.
rem Needs the user environment variable CHUI_SEC_USER_AGENT ("Name email"), set once with setx.
rem Data lives outside OneDrive (sync locks stalled the job): CHUI_DATA_DIR, else %USERPROFILE%\ChuiData
rem when it exists, else the repo's data\. scripts\backup_data.py copies it back into OneDrive as zips.
rem Runs at most once a calendar day, so the task can have several triggers (morning, evening, logon,
rem unlock) and a laptop that slept through one still runs. "run_daily.cmd --force" runs again anyway.
rem Exit code: that of scripts\run_daily.py (1 if any series failed), or 1 if the backup failed.
cd /d "%~dp0.."
if not defined CHUI_DATA_DIR if exist "%USERPROFILE%\ChuiData\chui.sqlite" set "CHUI_DATA_DIR=%USERPROFILE%\ChuiData"
if not defined CHUI_DATA_DIR set "CHUI_DATA_DIR=%CD%\data"
if not exist "%CHUI_DATA_DIR%" mkdir "%CHUI_DATA_DIR%"
set "STAMP=%CHUI_DATA_DIR%\last_daily_run.txt"
set "LAST="
if exist "%STAMP%" set /p LAST=<"%STAMP%"
if "%LAST%"=="%date%" if not "%~1"=="--force" exit /b 0
set "PY=C:\Users\benon\AppData\Local\Programs\Python\Python312\python.exe"
set "LOG=%CHUI_DATA_DIR%\daily.log"
echo ===== %date% %time% (data: %CHUI_DATA_DIR%) >> "%LOG%"
"%PY%" -u scripts\run_daily.py --days 60 >> "%LOG%" 2>&1
set "RC=%ERRORLEVEL%"
"%PY%" -u scripts\fill_missing.py --gap 90 --stale 3 >> "%LOG%" 2>&1
"%PY%" -u scripts\backup_data.py >> "%LOG%" 2>&1
if errorlevel 1 set "RC=1"
>"%STAMP%" echo %date%
echo ===== done %date% %time% exit %RC% >> "%LOG%"
exit /b %RC%
