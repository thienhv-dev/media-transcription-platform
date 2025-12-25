#!/usr/bin/env python3
"""
Media Transcription Worker
==========================
Listens for jobs from Redis queue and processes video/audio files
using OpenAI Whisper for speech-to-text transcription.

Features:
- Download media from MinIO
- Extract audio using FFmpeg
- Transcribe using Whisper
- Generate TXT and SRT output
- Update job status and progress in Redis
"""

import os
import sys
import json
import time
import logging
import tempfile
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any

import redis
import whisper
from minio import Minio
from minio.error import S3Error

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger('transcription-worker')


class TranscriptionWorker:
    """Worker class for processing transcription jobs"""
    
    def __init__(self):
        """Initialize worker with configuration from environment"""
        # Redis configuration
        self.redis_host = os.environ.get('REDIS_HOST', 'redis')
        self.redis_port = int(os.environ.get('REDIS_PORT', 6379))
        self.redis_password = os.environ.get('REDIS_PASSWORD', None)
        self.redis_queue = os.environ.get('REDIS_QUEUE', 'transcription_jobs')
        
        # MinIO configuration
        self.minio_endpoint = os.environ.get('MINIO_ENDPOINT', 'minio:9000')
        self.minio_access_key = os.environ.get('MINIO_ACCESS_KEY', 'minioadmin')
        self.minio_secret_key = os.environ.get('MINIO_SECRET_KEY', 'minioadmin123')
        self.minio_bucket = os.environ.get('MINIO_BUCKET', 'transcription')
        self.minio_secure = os.environ.get('MINIO_SECURE', 'false').lower() == 'true'
        
        # Whisper configuration
        self.whisper_model_name = os.environ.get('WHISPER_MODEL', 'base')
        self.whisper_language = os.environ.get('WHISPER_LANGUAGE', None)
        
        # Temp directory
        self.temp_dir = Path(os.environ.get('TEMP_DIR', '/tmp/transcription'))
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize clients
        self.redis_client: Optional[redis.Redis] = None
        self.minio_client: Optional[Minio] = None
        self.whisper_model = None
        
    def connect(self):
        """Connect to Redis and MinIO"""
        logger.info("Connecting to services...")
        
        # Connect to Redis
        self.redis_client = redis.Redis(
            host=self.redis_host,
            port=self.redis_port,
            password=self.redis_password if self.redis_password else None,
            decode_responses=True
        )
        self.redis_client.ping()
        logger.info(f"✓ Connected to Redis at {self.redis_host}:{self.redis_port}")
        
        # Connect to MinIO
        self.minio_client = Minio(
            self.minio_endpoint,
            access_key=self.minio_access_key,
            secret_key=self.minio_secret_key,
            secure=self.minio_secure
        )
        self.minio_client.list_buckets()
        logger.info(f"✓ Connected to MinIO at {self.minio_endpoint}")
        
        # Load Whisper model
        logger.info(f"Loading Whisper model: {self.whisper_model_name}")
        self.whisper_model = whisper.load_model(self.whisper_model_name)
        logger.info(f"✓ Whisper model '{self.whisper_model_name}' loaded")
        
    def update_job_status(self, job_id: str, status: str, progress: int = 0, 
                          message: str = "", result: Dict = None):
        """Update job status in Redis"""
        job_data = {
            'status': status,
            'progress': progress,
            'message': message,
            'updated_at': datetime.utcnow().isoformat()
        }
        if result:
            job_data['result'] = result
            
        self.redis_client.hset(f"job:{job_id}", mapping={
            k: json.dumps(v) if isinstance(v, dict) else str(v) 
            for k, v in job_data.items()
        })
        logger.info(f"Job {job_id}: {status} ({progress}%) - {message}")
        
    def download_file(self, object_name: str, local_path: Path) -> bool:
        """Download file from MinIO"""
        try:
            self.minio_client.fget_object(
                self.minio_bucket,
                object_name,
                str(local_path)
            )
            logger.info(f"Downloaded: {object_name} -> {local_path}")
            return True
        except S3Error as e:
            logger.error(f"Failed to download {object_name}: {e}")
            return False
            
    def upload_file(self, local_path: Path, object_name: str) -> bool:
        """Upload file to MinIO"""
        try:
            self.minio_client.fput_object(
                self.minio_bucket,
                object_name,
                str(local_path)
            )
            logger.info(f"Uploaded: {local_path} -> {object_name}")
            return True
        except S3Error as e:
            logger.error(f"Failed to upload {local_path}: {e}")
            return False
            
    def extract_audio(self, input_path: Path, output_path: Path) -> bool:
        """Extract audio from video using FFmpeg"""
        try:
            cmd = [
                'ffmpeg', '-y',
                '-i', str(input_path),
                '-vn',  # No video
                '-acodec', 'pcm_s16le',  # PCM format
                '-ar', '16000',  # 16kHz sample rate
                '-ac', '1',  # Mono
                str(output_path)
            ]
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True,
                timeout=600  # 10 minutes timeout
            )
            if result.returncode == 0:
                logger.info(f"Audio extracted: {output_path}")
                return True
            else:
                logger.error(f"FFmpeg error: {result.stderr}")
                return False
        except subprocess.TimeoutExpired:
            logger.error("FFmpeg timeout")
            return False
        except Exception as e:
            logger.error(f"Audio extraction failed: {e}")
            return False
            
    def transcribe_audio(self, audio_path: Path) -> Dict[str, Any]:
        """Transcribe audio using Whisper"""
        options = {}
        if self.whisper_language:
            options['language'] = self.whisper_language
            
        result = self.whisper_model.transcribe(
            str(audio_path),
            **options
        )
        return result
        
    def generate_srt(self, segments: list) -> str:
        """Generate SRT subtitle content from Whisper segments"""
        srt_content = []
        for i, segment in enumerate(segments, 1):
            start = self._format_timestamp(segment['start'])
            end = self._format_timestamp(segment['end'])
            text = segment['text'].strip()
            srt_content.append(f"{i}\n{start} --> {end}\n{text}\n")
        return "\n".join(srt_content)
        
    def _format_timestamp(self, seconds: float) -> str:
        """Format seconds to SRT timestamp (HH:MM:SS,mmm)"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
        
    def process_job(self, job_data: Dict[str, Any]):
        """Process a single transcription job"""
        job_id = job_data.get('job_id')
        input_file = job_data.get('input_file')
        
        if not job_id or not input_file:
            logger.error(f"Invalid job data: {job_data}")
            return
            
        logger.info(f"Processing job: {job_id}")
        
        try:
            # Update status: processing
            self.update_job_status(job_id, 'processing', 0, 'Starting transcription')
            
            # Create temp directory for this job
            job_temp_dir = self.temp_dir / job_id
            job_temp_dir.mkdir(parents=True, exist_ok=True)
            
            # Download input file
            self.update_job_status(job_id, 'processing', 10, 'Downloading file')
            input_path = job_temp_dir / Path(input_file).name
            if not self.download_file(input_file, input_path):
                raise Exception(f"Failed to download {input_file}")
                
            # Extract audio
            self.update_job_status(job_id, 'processing', 30, 'Extracting audio')
            audio_path = job_temp_dir / 'audio.wav'
            if not self.extract_audio(input_path, audio_path):
                raise Exception("Failed to extract audio")
                
            # Transcribe
            self.update_job_status(job_id, 'processing', 50, 'Transcribing audio')
            result = self.transcribe_audio(audio_path)
            
            # Generate outputs
            self.update_job_status(job_id, 'processing', 80, 'Generating output files')
            
            # Save TXT
            txt_path = job_temp_dir / 'transcript.txt'
            txt_path.write_text(result['text'])
            
            # Save SRT
            srt_path = job_temp_dir / 'transcript.srt'
            srt_content = self.generate_srt(result['segments'])
            srt_path.write_text(srt_content)
            
            # Upload results
            self.update_job_status(job_id, 'processing', 90, 'Uploading results')
            output_prefix = f"results/{job_id}"
            
            txt_object = f"{output_prefix}/transcript.txt"
            srt_object = f"{output_prefix}/transcript.srt"
            
            self.upload_file(txt_path, txt_object)
            self.upload_file(srt_path, srt_object)
            
            # Complete
            self.update_job_status(
                job_id, 'completed', 100, 'Transcription completed',
                result={
                    'txt_file': txt_object,
                    'srt_file': srt_object,
                    'language': result.get('language', 'unknown'),
                    'duration': result.get('duration', 0)
                }
            )
            
            # Cleanup
            import shutil
            shutil.rmtree(job_temp_dir, ignore_errors=True)
            
        except Exception as e:
            logger.exception(f"Job {job_id} failed: {e}")
            self.update_job_status(job_id, 'failed', 0, str(e))
            
    def run(self):
        """Main worker loop"""
        logger.info("=" * 60)
        logger.info("Media Transcription Worker Started")
        logger.info("=" * 60)
        
        self.connect()
        
        logger.info(f"Listening for jobs on queue: {self.redis_queue}")
        
        while True:
            try:
                # Blocking pop from queue (timeout 5 seconds)
                result = self.redis_client.blpop(self.redis_queue, timeout=5)
                
                if result:
                    _, job_json = result
                    job_data = json.loads(job_json)
                    self.process_job(job_data)
                    
            except redis.ConnectionError as e:
                logger.error(f"Redis connection lost: {e}")
                time.sleep(5)
                self.connect()
            except KeyboardInterrupt:
                logger.info("Shutting down worker...")
                break
            except Exception as e:
                logger.exception(f"Unexpected error: {e}")
                time.sleep(1)


def main():
    """Entry point"""
    worker = TranscriptionWorker()
    worker.run()


if __name__ == "__main__":
    main()

