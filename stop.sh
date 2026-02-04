#!/bin/bash

# Stop Script for Agentic RAG System

echo "🛑 Stopping Agentic RAG System..."

docker-compose down

echo "✅ System stopped successfully"
echo ""
echo "💡 To remove all data and start fresh:"
echo "   docker-compose down -v"
echo ""
echo "🔄 To restart:"
echo "   ./start.sh"