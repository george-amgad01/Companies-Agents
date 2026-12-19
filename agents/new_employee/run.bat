@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo.
echo   BUILD: v3-arabic-retrieval
echo.
if exist "key.txt" goto havekey
if exist "..\Onboarding_Agent_EN\key.txt" copy /y "..\Onboarding_Agent_EN\key.txt" "key.txt" >nul
if exist "F:\agent2\Onboarding_Agent_EN\key.txt" copy /y "F:\agent2\Onboarding_Agent_EN\key.txt" "key.txt" >nul
if exist "key.txt" goto havekey
echo Paste your API key and press Enter:
set /p OPENAI_API_KEY=
>key.txt echo %OPENAI_API_KEY%
goto keydone
:havekey
set /p OPENAI_API_KEY=<key.txt
:keydone
set OPENAI_BASE_URL=https://ai-gateway.kilo.ai/api/v1
set OPENAI_MODEL=kilo-auto/free
set BUDDY_LLM=openai
python main.py
echo.
pause
