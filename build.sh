#!/bin/bash
# build.sh - Build Docker images

echo "Building Docker images..."

echo "Building API server image..."
docker build -t fabric-sql-api:latest -f Dockerfile.api .

echo "Building Streamlit app image..."
docker build -t fabric-sql-streamlit:latest -f Dockerfile.streamlit .

echo "Build completed!"
echo "Run 'docker-compose up -d' to start the services"
