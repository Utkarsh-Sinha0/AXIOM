# AXIOM MAX - Test Runner with PostgreSQL
# This script runs tests using docker-compose with a test database

Write-Host "Starting test database..." -ForegroundColor Cyan
docker-compose -f docker-compose.test.yml up -d db

Write-Host "Waiting for database to be ready..." -ForegroundColor Cyan
Start-Sleep -Seconds 5

Write-Host "`nRunning tests..." -ForegroundColor Cyan
docker-compose -f docker-compose.test.yml run --rm api-test

$exitCode = $LASTEXITCODE

Write-Host "`nCleaning up..." -ForegroundColor Cyan
docker-compose -f docker-compose.test.yml down

Write-Host "`nTests completed with exit code: $exitCode" -ForegroundColor $(if ($exitCode -eq 0) { "Green" } else { "Red" })
exit $exitCode
