@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1

if not exist "dataman\logic.py" goto wrong_folder
if not exist "templates\home.html" goto wrong_folder
if not exist "static\dataman.css" goto wrong_folder
if not exist "requirements.txt" goto wrong_folder
if not exist "app.py" goto wrong_folder
findstr /L /C:"webbrowser.open_new_tab" "app.py" >nul
if errorlevel 1 goto old_source

set "DM_PYTHON=.venv\Scripts\python.exe"
if exist "%DM_PYTHON%" goto dependencies
echo Creating the project's Python environment...
where py >nul 2>&1
if errorlevel 1 goto use_python
py -3 -m venv .venv
if errorlevel 1 goto setup_error
goto dependencies

:use_python
python -m venv .venv
if errorlevel 1 goto setup_error

:dependencies
"%DM_PYTHON%" -c "import flask, PyInstaller; assert int(PyInstaller.__version__.split('.')[0]) >= 6" >nul 2>&1
if not errorlevel 1 goto build
echo Installing the project's missing build tools...
"%DM_PYTHON%" -m pip install -r requirements.txt "pyinstaller>=6"
if errorlevel 1 goto setup_error

:build
if not defined TEMP goto temp_error

:new_stage
set "DM_TOKEN=%RANDOM%-%RANDOM%"
set "DM_STAGE=%TEMP%\DataMan-build-%DM_TOKEN%"
set "DM_PENDING=dist\DataMan-%DM_TOKEN%.tmp"
if exist "%DM_STAGE%" goto new_stage
if exist "%DM_PENDING%" goto new_stage
mkdir "%DM_STAGE%"
if errorlevel 1 goto temp_error

echo Building DataMan in "%DM_STAGE%". Please wait.
"%DM_PYTHON%" -m PyInstaller --noconfirm --onefile --name DataMan ^
  --workpath "%DM_STAGE%\work" --specpath "%DM_STAGE%" --distpath "%DM_STAGE%\out" ^
  --add-data "%CD%\templates:templates" --add-data "%CD%\static:static" "%CD%\app.py"
if errorlevel 1 goto build_error
if not exist "%DM_STAGE%\out\DataMan.exe" goto build_error

rem Finish copying before replacing the previous executable.
if not exist "dist\" mkdir "dist"
if not exist "dist\" goto publish_error
copy /b /y "%DM_STAGE%\out\DataMan.exe" "%DM_PENDING%" >nul
if errorlevel 1 goto publish_error
"%DM_PYTHON%" -c "import os, sys; os.replace(sys.argv[1], sys.argv[2])" "%DM_PENDING%" "dist\DataMan.exe"
if errorlevel 1 goto publish_error
rmdir /s /q "%DM_STAGE%"
echo.
echo Starting the rebuilt executable at "%CD%\dist\DataMan.exe".
".\dist\DataMan.exe"
if errorlevel 1 goto launch_error
popd
exit /b 0

:wrong_folder
echo Copy BOTH files from the repair ZIP into your DataMan project folder.
echo Choose the folder that already contains app.py, dataman, templates, and static.
goto failed

:old_source
echo This folder still contains the old app.py.
echo Copy app.py from the repair ZIP into this folder and choose Replace.
goto failed

:setup_error
echo Python setup failed. Review the message above and confirm Python 3.10 or newer is installed.
goto failed

:temp_error
echo Windows could not create a build folder in "%TEMP%".
goto failed

:build_error
echo PyInstaller could not finish the build. See its message above.
echo Build files are in "%DM_STAGE%".
goto failed

:publish_error
if exist "%DM_PENDING%" del /q "%DM_PENDING%"
echo DataMan built successfully, but Windows could not save it to "%CD%\dist\DataMan.exe".
echo Close any running copy of DataMan. Then copy DataMan.exe from "%DM_STAGE%\out" into your dist folder.
goto failed

:launch_error
echo DataMan could not keep running. If port 5000 is already in use by an earlier DataMan window, stop that copy with Ctrl+C and open dist\DataMan.exe again.

:failed
echo.
pause
popd
exit /b 1
