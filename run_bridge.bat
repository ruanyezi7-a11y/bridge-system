@echo off
setlocal

cd /d "%~dp0"

echo Running Dashen + dbskill bridge system...
echo.

for /f "tokens=2,*" %%A in ('reg query HKCU\Environment /v OPENAI_API_KEY 2^>nul') do set "OPENAI_API_KEY=%%B"
for /f "tokens=2,*" %%A in ('reg query HKCU\Environment /v OPENAI_BASE_URL 2^>nul') do set "OPENAI_BASE_URL=%%B"
for /f "tokens=2,*" %%A in ('reg query HKCU\Environment /v OPENAI_MODEL 2^>nul') do set "OPENAI_MODEL=%%B"

if not defined OPENAI_API_KEY (
  echo OPENAI_API_KEY is not configured.
  echo To configure DeepSeek, double-click setup_deepseek.bat first.
  echo.
  pause
  exit /b 1
)

if not defined OPENAI_BASE_URL set "OPENAI_BASE_URL=https://api.deepseek.com"
echo %OPENAI_BASE_URL% | find /I "api.deepseek.com" >nul
if not errorlevel 1 set "OPENAI_MODEL=deepseek-v4-pro"
if not defined OPENAI_MODEL set "OPENAI_MODEL=deepseek-v4-pro"

set OPENAI_TIMEOUT=300
echo Model: %OPENAI_MODEL%
echo Quality: strong
echo.
python run.py --auto-import-downloads --auto-trends --auto-memes --llm on --quality strong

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
