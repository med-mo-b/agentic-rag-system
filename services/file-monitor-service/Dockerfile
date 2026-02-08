FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install uv
RUN pip install uv

COPY pyproject.toml ./
COPY src/ ./src/

RUN uv pip install --system -e .

CMD ["python", "-m", "src.main"]
