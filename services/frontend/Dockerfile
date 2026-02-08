# Build stage
FROM oven/bun:1.3-alpine AS builder
WORKDIR /app

COPY package.json bun.lockb* ./
RUN bun install --frozen-lockfile || bun install

COPY . .
RUN bun run build

# Production stage
FROM oven/bun:1.3-alpine
WORKDIR /app

COPY --from=builder /app/dist ./dist
COPY --from=builder /app/server.ts ./
COPY --from=builder /app/package.json ./

EXPOSE 3000
CMD ["bun", "run", "server.ts"]
