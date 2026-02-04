# Agentic RAG System

A production-ready, event-driven microservice architecture for an agentic Retrieval-Augmented Generation (RAG) system. This system automatically ingests documents from your NAS, creates a searchable knowledge base, and provides intelligent file organization capabilities.

## 🎯 Features

- **Automatic Document Ingestion**: Monitors your NAS and automatically processes new files
- **Vector Search**: Semantic search using Qdrant vector database
- **RAG Query System**: Answer questions based on your documents using LLM-powered retrieval
- **Intelligent File Organization**: Automatically organize files based on content analysis
- **Event-Driven Architecture**: Loosely coupled services communicating via NATS
- **Scalable**: Docker-based microservices that can be scaled independently
- **LangChain Integration**: Powerful agentic capabilities with LangChain
- **Retry Logic**: Built-in retry mechanisms with Tenacity for reliability

## 🏗️ Architecture

```
┌─────────────┐
│   Nginx     │ ← Reverse Proxy
└──────┬──────┘
       │
┌──────▼───────────┐
│  API Gateway     │ ← Single Entry Point
└──────┬───────────┘
       │
┌──────▼────────────────────────────┐
│        NATS Message Broker         │ ← Event Bus
└────┬────────────┬─────────┬───────┘
     │            │         │
┌────▼────┐  ┌───▼────┐  ┌▼──────────┐
│  File   │  │Ingest  │  │  RAG      │
│ Monitor │  │Service │  │  Agent    │
└─────────┘  └───┬────┘  └──┬────────┘
                 │           │
            ┌────▼───┐  ┌───▼─────┐
            │Qdrant  │  │  vLLM   │
            │Vector  │  │  LLM    │
            │  DB    │  │ Engine  │
            └────────┘  └─────────┘
```

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose
- NVIDIA GPU (for vLLM)
- NVIDIA Container Toolkit
- At least 16GB RAM
- NAS or external storage mounted on your system

### Installation

1. **Clone the repository**:
```bash
git clone <your-repo>
cd agentic-rag-system
```

2. **Configure environment variables**:
```bash
cp .env.example .env
# Edit .env and set your NAS_PATH
nano .env
```

3. **Set your NAS path** in `.env`:
```bash
NAS_PATH=/path/to/your/nas
```

4. **Start the system**:
```bash
docker-compose up -d
```

5. **Check service health**:
```bash
curl http://localhost:8080/health
```

## 📦 Services

### 1. File Monitor Service
- **Port**: N/A (background service)
- **Function**: Watches NAS directories for new/modified files
- **Events**: Publishes `file.detected` events to NATS

### 2. Ingestion Service
- **Port**: 8001
- **Function**: Processes files, chunks text, generates embeddings
- **API Endpoints**:
  - `POST /ingest` - Manually trigger file ingestion
  - `GET /health` - Health check
  - `GET /stats` - Ingestion statistics

### 3. RAG Agent Service
- **Port**: 8002
- **Function**: RAG queries and file organization
- **API Endpoints**:
  - `POST /query` - Query the knowledge base
  - `POST /organize-files` - Organize files by content
  - `GET /health` - Health check
  - `GET /stats` - Service statistics

### 4. Task Orchestrator Service
- **Port**: 8003
- **Function**: Manages multi-step workflows
- **API Endpoints**:
  - `GET /tasks/{task_id}` - Get task status
  - `GET /health` - Health check

### 5. API Gateway
- **Port**: 8080
- **Function**: Single entry point for all services
- **API Endpoints**:
  - `POST /api/query` - Query RAG system
  - `POST /api/ingest` - Trigger ingestion
  - `POST /api/organize-files` - Organize files
  - `GET /health` - System health check

### Infrastructure Services
- **NATS**: Message broker (ports 4222, 8222)
- **Qdrant**: Vector database (ports 6333, 6334)
- **vLLM**: LLM inference (port 8000)
- **Redis**: State management (port 6379)
- **Nginx**: Reverse proxy (port 80)

## 🔧 Usage Examples

### Query the Knowledge Base

```bash
curl -X POST http://localhost:8080/api/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What are the main topics in the Q3 report?",
    "top_k": 5
  }'
```

### Manually Ingest a File

```bash
curl -X POST http://localhost:8080/api/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "file_path": "/data/nas/documents/report.pdf"
  }'
```

### Organize Files by Content

```bash
curl -X POST http://localhost:8080/api/organize-files \
  -H "Content-Type: application/json" \
  -d '{
    "source_path": "/data/nas/unsorted",
    "strategy": "content-based",
    "dry_run": true
  }'
```

### Python Client Example

```python
import httpx
import asyncio

async def query_rag():
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8080/api/query",
            json={
                "query": "Summarize the main findings",
                "top_k": 5
            }
        )
        result = response.json()
        print(f"Answer: {result['answer']}")
        print(f"Confidence: {result['confidence']}")

asyncio.run(query_rag())
```

## 📊 Monitoring

### View Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f rag-agent

# With timestamps
docker-compose logs -f --timestamps
```

### Check Service Status

```bash
# System health
curl http://localhost:8080/health | jq

# Qdrant stats
curl http://localhost:8001/stats | jq

# RAG agent stats
curl http://localhost:8002/stats | jq
```

### NATS Monitoring

Access NATS monitoring at: http://localhost:8222

## 🔄 Event Flow

### File Ingestion Flow
```
NAS File Created
    ↓
File Monitor Service (detects file)
    ↓ [file.detected]
NATS
    ↓
Ingestion Service (processes file)
    ↓
- Extract text
- Chunk document
- Generate embeddings
- Store in Qdrant
    ↓ [file.ingested]
NATS
```

### RAG Query Flow
```
User Query
    ↓
API Gateway
    ↓
RAG Agent Service
    ↓
- Generate query embedding
- Search Qdrant
- Retrieve relevant docs
- Generate answer with LLM
    ↓
Return Response
```

### File Organization Flow
```
User Request
    ↓
API Gateway
    ↓
File Organizer Agent
    ↓
- Scan source directory
- Analyze each file with RAG
- Determine categories
- Plan operations
- Execute (if not dry-run)
    ↓
Return Operations Report
```

## 🛠️ Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `NAS_PATH` | Path to your NAS mount | `/path/to/your/nas` |
| `HF_TOKEN` | Hugging Face API token | (optional) |
| `LOG_LEVEL` | Logging level | `INFO` |
| `CHUNK_SIZE` | Document chunk size | `512` |
| `CHUNK_OVERLAP` | Chunk overlap size | `50` |
| `MAX_RETRIES` | Max retry attempts | `3` |
| `TEMPERATURE` | LLM temperature | `0.7` |
| `MAX_TOKENS` | Max LLM tokens | `2048` |

### Adjusting Resources

Edit `docker-compose.yml` to adjust resources:

```yaml
services:
  vllm:
    deploy:
      resources:
        limits:
          memory: 16G
        reservations:
          devices:
            - capabilities: [gpu]
```

## 🐛 Troubleshooting

### vLLM GPU Issues

```bash
# Check GPU availability
nvidia-smi

# Check Docker GPU support
docker run --rm --gpus all nvidia/cuda:11.8.0-base-ubuntu22.04 nvidia-smi
```

### Qdrant Connection Issues

```bash
# Check if Qdrant is running
curl http://localhost:6333/healthz

# View Qdrant logs
docker-compose logs qdrant
```

### NATS Connection Issues

```bash
# Check NATS status
curl http://localhost:8222/healthz

# View NATS logs
docker-compose logs nats
```

### Services Not Starting

```bash
# Check service dependencies
docker-compose ps

# Restart specific service
docker-compose restart <service-name>

# Rebuild and restart
docker-compose up -d --build <service-name>
```

## 📈 Performance Optimization

### 1. Batch Processing
For large document sets, consider increasing batch sizes in `ingestion-service/src/clients/qdrant_client.py`:

```python
batch_size = 100  # Increase for faster bulk imports
```

### 2. vLLM Optimization
Adjust GPU memory utilization in `docker-compose.yml`:

```yaml
--gpu-memory-utilization 0.95  # Use more GPU memory
```

### 3. Qdrant Indexing
For better search performance with large collections, adjust indexing threshold:

```python
optimizers_config=models.OptimizersConfigDiff(
    indexing_threshold=5000  # Lower for faster initial indexing
)
```

## 🔐 Security Considerations

1. **API Authentication**: Add authentication middleware to API Gateway
2. **Network Isolation**: Use Docker networks to isolate services
3. **Secrets Management**: Use Docker secrets or external vault
4. **File Permissions**: Ensure proper permissions on NAS mount
5. **Rate Limiting**: Add rate limiting to prevent abuse

## 🧪 Testing

### Unit Tests

```bash
# Run tests for a specific service
cd services/ingestion-service
poetry run pytest
```

### Integration Tests

```bash
# Test the complete flow
./scripts/test_integration.sh
```

## 📚 Technology Stack

- **FastAPI**: Modern web framework for APIs
- **LangChain**: LLM application framework
- **FastStream**: Async streaming and event-driven framework
- **Qdrant**: Vector similarity search engine
- **vLLM**: High-performance LLM inference
- **NATS**: Cloud-native messaging system
- **Redis**: In-memory data store
- **Docker**: Containerization
- **Poetry**: Python dependency management
- **Tenacity**: Retry logic
- **Nginx**: Reverse proxy

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## 📝 License

MIT License - see LICENSE file for details

## 🙏 Acknowledgments

- Anthropic for Claude
- Qwen team for the LLM model
- Qdrant team for the vector database
- LangChain community

## 📧 Support

For issues and questions:
- Open an issue on GitHub
- Check the troubleshooting section
- Review logs: `docker-compose logs -f`

---

**Note**: This is a development/local setup. For production deployment, add:
- SSL/TLS certificates
- Proper authentication
- Monitoring and alerting
- Backup strategies
- Horizontal scaling configuration