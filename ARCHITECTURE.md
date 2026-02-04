# System Architecture

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         User/Client                             │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTP
                             ↓
┌─────────────────────────────────────────────────────────────────┐
│                      Nginx (Port 80)                             │
│                    Reverse Proxy Layer                           │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ↓
┌─────────────────────────────────────────────────────────────────┐
│                 API Gateway (Port 8080)                          │
│              Single Entry Point / Request Router                 │
└───────┬──────────────────────┬─────────────────┬────────────────┘
        │                      │                 │
        ↓                      ↓                 ↓
┌───────────────┐    ┌────────────────┐    ┌──────────────────┐
│  Ingestion    │    │   RAG Agent    │    │   Orchestrator   │
│  Service      │    │   Service      │    │   Service        │
│  (Port 8001)  │    │  (Port 8002)   │    │  (Port 8003)     │
└───────┬───────┘    └────────┬───────┘    └────────┬─────────┘
        │                     │                      │
        └─────────────────────┴──────────────────────┘
                              │
                 ┌────────────┴────────────┐
                 │                         │
                 ↓                         ↓
        ┌────────────────┐       ┌─────────────────┐
        │  NATS Broker   │       │     Redis       │
        │  (Port 4222)   │       │  (Port 6379)    │
        │  Event Bus     │       │  State Store    │
        └────────┬───────┘       └─────────────────┘
                 │
        ┌────────┴───────────────┐
        │                        │
        ↓                        ↓
┌───────────────┐       ┌────────────────┐
│ File Monitor  │       │   Qdrant       │
│   Service     │       │  (Port 6333)   │
│  Background   │       │  Vector DB     │
└───────┬───────┘       └────────┬───────┘
        │                        │
        ↓                        ↓
┌───────────────────────────────────────┐
│          NAS / File Storage           │
│        (Mounted at /data/nas)         │
└───────────────────────────────────────┘

                 ↓
        ┌────────────────┐
        │     vLLM       │
        │  (Port 8000)   │
        │  LLM Engine    │
        └────────────────┘
```

## Service Responsibilities

### 1. File Monitor Service
- **Input**: File system events from NAS
- **Output**: `file.detected` events to NATS
- **Dependencies**: NATS
- **Technology**: Python, Watchdog

### 2. Ingestion Service
- **Input**: `file.detected` events from NATS
- **Output**: Embeddings to Qdrant, `file.ingested` events
- **Dependencies**: NATS, Qdrant, vLLM
- **Technology**: FastAPI, LangChain, FastStream

### 3. RAG Agent Service
- **Input**: Query requests via API or NATS
- **Output**: Query responses with context
- **Dependencies**: Qdrant, vLLM, NATS
- **Technology**: FastAPI, LangChain, LangChain Agents

### 4. Task Orchestrator Service
- **Input**: Task creation events
- **Output**: Task status updates
- **Dependencies**: NATS, Redis
- **Technology**: FastAPI, FastStream, Redis

### 5. API Gateway
- **Input**: HTTP requests from clients
- **Output**: Proxied requests to services
- **Dependencies**: All application services
- **Technology**: FastAPI, httpx

## Data Flow

### Document Ingestion Flow
```
1. New file appears in NAS
   ↓
2. File Monitor detects change
   ↓
3. Publishes file.detected event to NATS
   ↓
4. Ingestion Service receives event
   ↓
5. Extracts text from document
   ↓
6. Chunks text into segments
   ↓
7. Generates embeddings via vLLM
   ↓
8. Stores vectors in Qdrant
   ↓
9. Publishes file.ingested event
```

### RAG Query Flow
```
1. User sends query via API Gateway
   ↓
2. Gateway forwards to RAG Agent Service
   ↓
3. RAG Agent generates query embedding
   ↓
4. Searches Qdrant for similar vectors
   ↓
5. Retrieves top-k relevant documents
   ↓
6. Builds context from retrieved docs
   ↓
7. Sends context + query to vLLM
   ↓
8. vLLM generates answer
   ↓
9. Returns answer + sources to user
```

### File Organization Flow
```
1. User requests file organization
   ↓
2. File Organizer Agent scans directory
   ↓
3. For each file:
   - Queries RAG system for content analysis
   - Determines category based on content
   - Plans move/copy/delete operation
   ↓
4. Returns operation plan (or executes if not dry-run)
```

## Event Types

### NATS Topics

| Topic | Publisher | Subscriber | Payload |
|-------|-----------|------------|---------|
| `file.detected` | File Monitor | Ingestion Service | File metadata |
| `file.ingested` | Ingestion Service | Orchestrator | Ingestion result |
| `file.ingestion.error` | Ingestion Service | Orchestrator | Error details |
| `query.request` | API Gateway | RAG Agent | Query data |
| `query.response` | RAG Agent | API Gateway | Query result |
| `query.error` | RAG Agent | API Gateway | Error details |
| `task.create` | Orchestrator | Orchestrator | Task data |
| `task.started` | Orchestrator | Clients | Task status |
| `files.organized` | RAG Agent | Orchestrator | Organization result |

## Scaling Considerations

### Horizontal Scaling
- **File Monitor**: One instance per NAS mount point
- **Ingestion Service**: Multiple instances with NATS queue groups
- **RAG Agent Service**: Multiple instances with load balancing
- **Task Orchestrator**: Single instance (uses Redis for state)

### Vertical Scaling
- **vLLM**: Requires GPU resources, scale by adding more GPUs
- **Qdrant**: Can handle millions of vectors, scale by adding more memory
- **Redis**: Fast in-memory operations, scale by adding more RAM

## Network Architecture

```
┌─────────────────────────────────────┐
│         rag-network (bridge)        │
│                                     │
│  All services communicate via       │
│  this Docker network                │
│                                     │
│  Service discovery via DNS          │
│  (e.g., nats:4222, qdrant:6333)   │
└─────────────────────────────────────┘
```

## Storage

### Persistent Volumes
- `qdrant-data`: Vector database storage
- `redis-data`: Redis persistence
- `models-cache`: Downloaded model weights
- NAS mount: Read/write file operations

### Temporary Storage
- Each service uses `/home/claude` for temporary work
- Cleaned up on container restart