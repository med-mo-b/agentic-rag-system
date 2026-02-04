#!/bin/bash

# Test Script for Agentic RAG System

set -e

API_URL="http://localhost:8080"

echo "🧪 Testing Agentic RAG System..."
echo ""

# Test 1: Health Check
echo "1️⃣  Testing health endpoint..."
response=$(curl -s -w "\n%{http_code}" $API_URL/health)
http_code=$(echo "$response" | tail -n1)
body=$(echo "$response" | head -n-1)

if [ "$http_code" = "200" ]; then
    echo "✅ Health check passed"
    echo "$body" | jq '.'
else
    echo "❌ Health check failed (HTTP $http_code)"
    exit 1
fi
echo ""

# Test 2: Query (will fail if no documents ingested yet)
echo "2️⃣  Testing query endpoint..."
response=$(curl -s -w "\n%{http_code}" -X POST $API_URL/api/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "test query",
    "top_k": 3
  }')

http_code=$(echo "$response" | tail -n1)
body=$(echo "$response" | head -n-1)

if [ "$http_code" = "200" ]; then
    echo "✅ Query endpoint working"
    echo "$body" | jq '.answer, .confidence'
else
    echo "⚠️  Query endpoint returned HTTP $http_code (may be expected if no documents)"
    echo "$body" | jq '.'
fi
echo ""

# Test 3: Service Status
echo "3️⃣  Checking individual services..."

services=("ingestion-service:8001" "rag-agent:8002" "task-orchestrator:8003")

for service in "${services[@]}"; do
    IFS=':' read -r name port <<< "$service"
    if curl -s http://localhost:$port/health > /dev/null 2>&1; then
        echo "✅ $name is healthy"
    else
        echo "❌ $name is not responding"
    fi
done
echo ""

# Test 4: Docker Services
echo "4️⃣  Checking Docker services..."
docker-compose ps

echo ""
echo "✅ All tests complete!"
echo ""
echo "📝 Next steps:"
echo "   1. Place files in your NAS path: $NAS_PATH"
echo "   2. Wait for ingestion (check logs: docker-compose logs -f ingestion-service)"
echo "   3. Query your documents!"