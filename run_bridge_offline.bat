@echo off
setlocal

cd /d "%~dp0"

echo Running Dashen + dbskill bridge system in offline rules mode...
echo.

python run.py --auto-import-downloads --auto-trends --auto-memes --llm off

if errorlevel 1 (
  echo.
  echo Run failed. Please check whether the Posts CSV is in your Downloads folder.
  pause
  exit /b 1
)

echo.
echo Opening today's plan...
start "" "%~dp0output\latest_today_plan.md"
start "" "%~dp0output\latest_passport_update_suggestion.md"

echo.
echo Done.
pause
