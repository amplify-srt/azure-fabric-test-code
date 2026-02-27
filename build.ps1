# build.ps1 - Build Docker images (PowerShell)

Write-Host "Building Docker images..." -ForegroundColor Green

Write-Host "Building API server image..." -ForegroundColor Cyan
docker build -t fabric-sql-api:latest -f Dockerfile.api .

Write-Host "Building Streamlit app image..." -ForegroundColor Cyan
docker build -t fabric-sql-streamlit:latest -f Dockerfile.streamlit .

Write-Host "Build completed!" -ForegroundColor Green
Write-Host "Run 'docker-compose up -d' to start the services" -ForegroundColor Yellow
