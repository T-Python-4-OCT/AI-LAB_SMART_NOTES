$ErrorActionPreference = 'Stop'
$env:AI_PRACTICE_MODE = 'off'
$env:ANTHROPIC_BASE_URL = 'http://localhost:11434'
$env:ANTHROPIC_API_KEY = 'ollama'
$env:AI_MODEL = 'gemma4:e2b'
$env:DEBUG = 'False'
Set-Location -LiteralPath $PSScriptRoot
& (Join-Path $PSScriptRoot '..\venv\Scripts\python.exe') manage.py runserver --no-color --noreload 127.0.0.1:8001

