# Media Transcription Platform - Docker Setup

## 🏗️ Architecture

```
                    ┌─────────────┐
                    │   Client    │
                    └──────┬──────┘
                           │ HTTP :80
                    ┌──────▼──────┐
                    │    Nginx    │
                    │  (Reverse   │
                    │   Proxy)    │
                    └──────┬──────┘
                           │ FastCGI :9000
                    ┌──────▼──────┐
                    │   Laravel   │
                    │     API     │
                    └──────┬──────┘
                           │
          ┌────────────────┼────────────────┐
          │                │                │
    ┌─────▼─────┐    ┌─────▼─────┐    ┌─────▼─────┐
    │ PostgreSQL│    │   Redis   │    │   MinIO   │
    │  (DB)     │    │  (Queue)  │    │  (S3)     │
    └───────────┘    └─────┬─────┘    └─────┬─────┘
                           │                │
                    ┌──────▼────────────────▼──────┐
                    │         Worker(s)            │
                    │   (Python + Whisper)         │
                    │   - Listen Redis queue       │
                    │   - Download from MinIO      │
                    │   - Transcribe with Whisper  │
                    │   - Upload results to MinIO  │
                    └──────────────────────────────┘
```

## 🚀 Quick Start

### 1. Setup Environment

```bash
# Copy environment file
cp env.example .env

# Edit configuration
nano .env
```

### 2. Build and Start

```bash
# Build all images
docker compose build

# Start all services
docker compose up -d

# View logs
docker compose logs -f
```

### 3. Scale Workers

```bash
# Scale to 3 worker instances
docker compose up -d --scale worker=3

# Check running containers
docker compose ps
```

## 📁 Services

| Service | Description | Port(s) |
|---------|-------------|---------|
| `nginx` | Reverse proxy | 80 (HTTP) |
| `api` | Laravel API | 9000 (internal) |
| `worker` | Python transcription worker | - (no ports) |
| `postgres` | PostgreSQL database | 5432 |
| `redis` | Redis queue/cache | 6379 |
| `minio` | S3-compatible storage | 9000 (API), 9001 (Console) |

## 🔧 Configuration

### Environment Variables

See `env.example` for all available configuration options.

Key settings:

| Variable | Description | Default |
|----------|-------------|---------|
| `WHISPER_MODEL` | Whisper model size | `base` |
| `WORKER_CPU_LIMIT` | CPU limit per worker | `2.0` |
| `WORKER_MEMORY_LIMIT` | Memory limit per worker | `4G` |

### Whisper Models

| Model | Size | VRAM | Speed | Quality |
|-------|------|------|-------|---------|
| `tiny` | 39M | ~1GB | Fast | Low |
| `base` | 74M | ~1GB | Fast | Medium |
| `small` | 244M | ~2GB | Medium | Good |
| `medium` | 769M | ~5GB | Slow | High |
| `large` | 1550M | ~10GB | Very Slow | Best |

## 📊 Monitoring

### Health Checks

All services have built-in health checks:

```bash
# Check service health
docker compose ps

# View health status
docker inspect --format='{{.State.Health.Status}}' transcription_api
```

### Logs

```bash
# All services
docker compose logs -f

# Specific service
docker compose logs -f worker

# Last 100 lines
docker compose logs --tail=100 api
```

## 🔄 Common Operations

### Rebuild Services

```bash
# Rebuild a specific service
docker compose build api

# Rebuild and restart
docker compose up -d --build api
```

### Database

```bash
# Access PostgreSQL
docker compose exec postgres psql -U transcription_user -d transcription

# Backup database
docker compose exec postgres pg_dump -U transcription_user transcription > backup.sql
```

### MinIO

Access MinIO Console at: http://localhost:9001

Default credentials:
- Username: `minioadmin`
- Password: `minioadmin123` (change in production!)

### Redis

```bash
# Access Redis CLI
docker compose exec redis redis-cli

# Monitor queue
docker compose exec redis redis-cli monitor
```

## 🛠️ Development

### Local Development

```bash
# Start with dev overrides
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d
```

### Debugging

```bash
# Enter container shell
docker compose exec api sh
docker compose exec worker bash

# View real-time logs
docker compose logs -f --tail=50
```

## 🔒 Production Considerations

1. **Secrets**: Use Docker secrets or external secret management
2. **Volumes**: Use external volumes or cloud storage
3. **Network**: Use overlay networks for multi-host deployment
4. **Monitoring**: Add Prometheus/Grafana stack
5. **Backup**: Implement automated backup for PostgreSQL and MinIO
6. **SSL**: Add SSL termination at nginx level

## 🧹 Cleanup

```bash
# Stop all services
docker compose down

# Remove volumes (WARNING: deletes all data)
docker compose down -v

# Remove all including images
docker compose down -v --rmi all
```

## 📝 File Structure

```
docker/
├── config/
│   ├── conf.d/
│   │   └── api.conf          # Nginx server config
│   └── nginx.conf            # Nginx main config
├── init-db/
│   └── 01-init.sql           # PostgreSQL init script
├── Dockerfile_api            # Laravel API image
├── Dockerfile_nginx          # Nginx image
├── Dockerfile_worker         # Python worker image
├── entrypoint_worker.sh      # Worker startup script
├── healthcheck.py            # Worker health check
├── requirements_worker.txt   # Python dependencies
└── README.md                 # This file
```

