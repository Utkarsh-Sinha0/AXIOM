# AXIOM MAX - Quick Test Runner
# This script runs the backend tests using Docker
# By default, skips slow tests to prevent hanging

param(
    [switch]$IncludeSlow = $false,
    [switch]$VeryVerbose = $false
)

Write-Host "Building test image..." -ForegroundColor Cyan
docker build -t axiom_max-api-test --target test -f backend/Dockerfile .

if ($LASTEXITCODE -ne 0) {
    Write-Host "Build failed!" -ForegroundColor Red
    exit 1
}

# Build pytest arguments
$pytestArgs = if ($IncludeSlow) {
    if ($VeryVerbose) { "-vv" } else { "-v" }
} else {
    if ($VeryVerbose) { "-vv -m 'not slow'" } else { "-v -m 'not slow'" }
}

Write-Host "`nRunning tests (slow tests: $(if ($IncludeSlow) { 'included' } else { 'skipped' }))..." -ForegroundColor Cyan
docker run --rm `
    -e DATABASE_URL="sqlite+aiosqlite:///./test.db" `
    -e RAG_ENABLED="false" `
    -e DB_INIT_ON_STARTUP="false" `
    -e AXIOM_AGENTIC_MODE="1" `
    axiom_max-api-test `
    python -m pytest $pytestArgs --maxfail=1 /app/backend/tests

Write-Host "`nTests completed with exit code: $LASTEXITCODE" -ForegroundColor $(if ($LASTEXITCODE -eq 0) { "Green" } else { "Red" })

if (-not $IncludeSlow) {
    Write-Host "`nTip: Run with -IncludeSlow to include slow tests" -ForegroundColor Yellow
}
