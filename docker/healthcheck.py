#!/usr/bin/env python3
"""
Health Check Script for Worker Container
Verifies connectivity to Redis and MinIO
"""

import os
import sys

def check_redis():
    """Check Redis connectivity"""
    try:
        import redis
        
        host = os.environ.get('REDIS_HOST', 'redis')
        port = int(os.environ.get('REDIS_PORT', 6379))
        password = os.environ.get('REDIS_PASSWORD', None)
        
        r = redis.Redis(
            host=host,
            port=port,
            password=password if password else None,
            socket_timeout=5
        )
        r.ping()
        print("✓ Redis: OK")
        return True
    except Exception as e:
        print(f"✗ Redis: FAILED - {e}")
        return False

def check_minio():
    """Check MinIO connectivity"""
    try:
        from minio import Minio
        
        endpoint = os.environ.get('MINIO_ENDPOINT', 'minio:9000')
        access_key = os.environ.get('MINIO_ACCESS_KEY', 'minioadmin')
        secret_key = os.environ.get('MINIO_SECRET_KEY', 'minioadmin123')
        secure = os.environ.get('MINIO_SECURE', 'false').lower() == 'true'
        
        client = Minio(
            endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure
        )
        client.list_buckets()
        print("✓ MinIO: OK")
        return True
    except Exception as e:
        print(f"✗ MinIO: FAILED - {e}")
        return False

def check_whisper():
    """Check Whisper availability"""
    try:
        import whisper
        print("✓ Whisper: OK")
        return True
    except Exception as e:
        print(f"✗ Whisper: FAILED - {e}")
        return False

def check_ffmpeg():
    """Check FFmpeg availability"""
    try:
        import subprocess
        result = subprocess.run(
            ['ffmpeg', '-version'],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            print("✓ FFmpeg: OK")
            return True
        else:
            print("✗ FFmpeg: FAILED - Non-zero exit code")
            return False
    except Exception as e:
        print(f"✗ FFmpeg: FAILED - {e}")
        return False

def main():
    """Run all health checks"""
    print("=" * 40)
    print("Worker Health Check")
    print("=" * 40)
    
    checks = [
        check_redis(),
        check_minio(),
        check_whisper(),
        check_ffmpeg()
    ]
    
    print("=" * 40)
    
    if all(checks):
        print("Overall Status: HEALTHY")
        sys.exit(0)
    else:
        print("Overall Status: UNHEALTHY")
        sys.exit(1)

if __name__ == "__main__":
    main()

