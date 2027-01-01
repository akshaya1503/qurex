$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$frontend = Join-Path $root "frontend"
$backend = Join-Path $root "backend"

Push-Location $frontend
$previousApiUrl = $env:VITE_API_URL
try {
    $env:VITE_API_URL = "/api"
    npm run build
}
finally {
    $env:VITE_API_URL = $previousApiUrl
    Pop-Location
}

Push-Location $backend
try {
    & .\.venv312\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
}
finally {
    Pop-Location
}
