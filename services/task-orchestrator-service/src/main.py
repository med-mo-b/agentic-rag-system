"""
Task Orchestrator Service - Manages complex multi-step workflows
"""
import logging
import json
from fastapi import FastAPI
from faststream.nats import NatsBroker
import redis.asyncio as aioredis
from contextlib import asynccontextmanager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize components
import os
broker = NatsBroker(os.getenv("NATS_URL", "nats://nats:4222"))
redis_client = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager"""
    global redis_client
    logger.info("Starting Task Orchestrator Service")
    await broker.start()
    redis_url = os.getenv("REDIS_URL", "redis://redis:6379")
    redis_client = await aioredis.from_url(redis_url, decode_responses=True)
    logger.info("Task Orchestrator Service started")
    
    yield
    
    logger.info("Shutting down Task Orchestrator Service")
    await broker.close()
    await redis_client.close()


app = FastAPI(
    title="Task Orchestrator Service",
    version="0.1.0",
    lifespan=lifespan
)


@broker.subscriber("task.create")
async def handle_task_creation(message: str):
    """Handle task creation requests"""
    try:
        task_data = json.loads(message)
        task_id = task_data.get("task_id")
        
        # Store task state in Redis
        await redis_client.hset(f"task:{task_id}", mapping={
            "status": "pending",
            "data": json.dumps(task_data)
        })
        
        logger.info(f"Created task: {task_id}")
        
        # Publish task started event
        await broker.publish(
            json.dumps({"task_id": task_id, "status": "started"}),
            subject="task.started"
        )
        
    except Exception as e:
        logger.error(f"Error handling task creation: {e}")


@app.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    """Get task status"""
    try:
        task_data = await redis_client.hgetall(f"task:{task_id}")
        if not task_data:
            return {"error": "Task not found"}
        return task_data
    except Exception as e:
        logger.error(f"Error getting task status: {e}")
        return {"error": str(e)}


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "task-orchestrator"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)