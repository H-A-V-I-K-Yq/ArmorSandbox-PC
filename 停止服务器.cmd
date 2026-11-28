@echo off
rem Stop the local Armor Sandbox server started by the launcher.
setlocal
cd /d "%~dp0"
set "PIDFILE=%~dp0.state\server.pid"
if not exist "%PIDFILE%" goto nostart
set "SPID="
for /f "usebackq delims=" %%i in ("%PIDFILE%") do if not defined SPID set "SPID=%%i"
if "%SPID%"=="" goto nostart
taskkill /PID %SPID% /F >nul 2>&1
echo Local server stopped, PID %SPID%.
del "%PIDFILE%" >nul 2>&1
del "%~dp0.state\port.txt" >nul 2>&1
ping -n 3 127.0.0.1 >nul
exit /b 0

:nostart
echo No running server found. Nothing to stop.
ping -n 2 127.0.0.1 >nul
