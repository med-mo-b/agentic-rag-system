#!/bin/bash

# Quick Start Script for Agentic RAG System
set -e

echo "🚀 Starting Agentic RAG System Setup..."

# Check if .env exists
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp .env.example .env
    echo "⚠️  Please edit .env and set your NAS_PATH before continuing!"
    echo "   Run: nano .env"
    exit 1
fi

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker and try again."
    exit 1
fi

# Check for NVIDIA GPU (optional)
if command -v nvidia-smi &> /dev/null; then
    echo "✅ NVIDIA GPU detected"
    nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
else
    echo "⚠️  No NVIDIA GPU detected. vLLM service may not work."
    echo "   Continue anyway? (y/n)"
    read -r response
    if [[ "$response" != "y" ]]; then
        exit 1
    fi
fi

# Pull Docker images
echo "📦 Pulling Docker images..."
docker-compose pull

# Build services
echo "🔨 Building services..."
docker-compose build

# Start infrastructure services first
echo "🏗️  Starting infrastructure services..."
docker-compose up -d nats redis qdrant

# Wait for infrastructure
echo "⏳ Waiting for infrastructure to be ready..."
sleep 10

# Start vLLM
echo "🤖 Starting vLLM (this may take a while on first run)..."
docker-compose up -d vllm

# Wait for vLLM
echo "⏳ Waiting for vLLM to download model and start..."
echo "   This can take 5-15 minutes on first run..."
sleep 30

# Start application services
echo "🚀 Starting application services..."
docker-compose up -d file-monitor ingestion-service rag-agent task-orchestrator

# Wait for services
echo "⏳ Waiting for services to initialize..."
sleep 15

# Start gateway and nginx
echo "🌐 Starting API Gateway and Nginx..."
docker-compose up -d api-gateway nginx

# Final check
echo "✅ System startup complete!"
echo ""
echo "🔍 Checking service health..."
sleep 5

# Health check
if curl -s http://localhost:8080/health > /dev/null; then
    echo "✅ API Gateway is healthy!"
    echo ""
    echo "🎉 System is ready!"
    echo ""
    echo "📚 Quick Links:"
    echo "   - API Gateway: http://localhost:8080"
    echo "   - Qdrant UI: http://localhost:6333/dashboard"
    echo "   - NATS Monitor: http://localhost:8222"
    echo ""
    echo "📖 Try a query:"
    echo "   curl -X POST http://localhost:8080/api/query \\"
    echo "     -H 'Content-Type: application/json' \\"
    echo "     -d '{\"query\": \"test\", \"top_k\": 5}'"
    echo ""
    echo "📊 View logs:"
    echo "   docker-compose logs -f"
else
    echo "⚠️  API Gateway health check failed. Checking logs..."
    docker-compose logs --tail=50 api-gateway
fi