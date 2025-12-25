#!/bin/bash
################################################################################
# Worker Entrypoint Script
# - Wait for dependencies (Redis, MinIO)
# - Download Whisper model if not cached
# - Start worker process
################################################################################

set -e

echo "================================================"
echo "Starting Media Transcription Worker"
echo "================================================"

# Function to wait for a service
wait_for_service() {
    local host=$1
    local port=$2
    local service=$3
    local max_attempts=30
    local attempt=1

    echo "Waiting for $service at $host:$port..."
    
    while [ $attempt -le $max_attempts ]; do
        if nc -z "$host" "$port" 2>/dev/null; then
            echo "$service is available!"
            return 0
        fi
        echo "Attempt $attempt/$max_attempts: $service not ready, waiting..."
        sleep 2
        attempt=$((attempt + 1))
    done

    echo "ERROR: $service at $host:$port is not available after $max_attempts attempts"
    exit 1
}

# Install netcat if not available
if ! command -v nc &> /dev/null; then
    echo "Installing netcat..."
    apt-get update && apt-get install -y netcat-openbsd
fi

# Wait for Redis
wait_for_service "${REDIS_HOST:-redis}" "${REDIS_PORT:-6379}" "Redis"

# Wait for MinIO
wait_for_service "${MINIO_ENDPOINT%%:*}" "${MINIO_ENDPOINT##*:}" "MinIO"

# Create temp directory if not exists
mkdir -p "${TEMP_DIR:-/tmp/transcription}"

# Pre-download Whisper model if specified
WHISPER_MODEL=${WHISPER_MODEL:-base}
echo "Checking Whisper model: $WHISPER_MODEL"

python -c "
import whisper
import os

model_name = os.environ.get('WHISPER_MODEL', 'base')
print(f'Loading Whisper model: {model_name}')
try:
    model = whisper.load_model(model_name)
    print(f'Whisper model {model_name} loaded successfully!')
except Exception as e:
    print(f'Warning: Could not pre-load model: {e}')
"

echo "================================================"
echo "Worker initialization complete"
echo "Starting main process..."
echo "================================================"

# Execute the main command
exec "$@"

