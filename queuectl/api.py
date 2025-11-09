from fastapi import FastAPI, HTTPException, status, Request, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
import logging
import traceback
import sys
import os
from enum import Enum

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from queuectl.worker import Job, JobState, JobStorage

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('queuectl_api.log')
    ]
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="QueueCTL API",
    description="API for managing background job queue",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Initialize storage
storage = JobStorage()

# Models
class JobBase(BaseModel):
    command: str
    max_retries: int = Field(3, ge=0)

class JobCreate(JobBase):
    id: Optional[str] = None

class JobResponse(JobBase):
    id: str
    state: str
    attempts: int
    created_at: str
    updated_at: str
    next_retry_at: Optional[str] = Field(default=None)
    error_message: Optional[str] = Field(default=None)
    exit_code: Optional[int] = Field(default=None)
    output: Optional[str] = Field(default=None)

    class Config:
        from_attributes = True

class HealthCheck(BaseModel):
    status: str
    version: str
    timestamp: str

# Middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger.info(f"Request: {request.method} {request.url}")
    try:
        response = await call_next(request)
        logger.info(f"Response: {response.status_code}")
        return response
    except Exception as e:
        logger.error(f"Error processing request: {str(e)}")
        logger.error(traceback.format_exc())
        raise

# Helper functions
def format_date(date_value):
    """Safely format a date to ISO format string."""
    if date_value is None:
        return None
    try:
        if hasattr(date_value, 'isoformat'):
            return date_value.isoformat()
        return str(date_value)
    except Exception as e:
        logger.warning(f"Error formatting date {date_value}: {str(e)}")
        return None

def job_to_response(job: Job) -> Optional[Dict[str, Any]]:
    """Convert Job to API response dictionary."""
    if job is None:
        return None
        
    try:
        # Ensure all required fields have default values
        job_dict = {
            'id': getattr(job, 'id', ''),
            'command': getattr(job, 'command', ''),
            'max_retries': int(getattr(job, 'max_retries', 0)),
            'state': getattr(job, 'state', JobState.PENDING.value),
            'attempts': int(getattr(job, 'attempts', 0)),
            'created_at': format_date(getattr(job, 'created_at', None)) or datetime.utcnow().isoformat(),
            'updated_at': format_date(getattr(job, 'updated_at', None)) or datetime.utcnow().isoformat(),
            'next_retry_at': format_date(getattr(job, 'next_retry_at', None)),
            'error_message': getattr(job, 'error_message', None),
            'exit_code': getattr(job, 'exit_code', None),
            'output': getattr(job, 'output', None)
        }
        
        # Convert state to string if it's an enum
        if hasattr(job_dict['state'], 'value'):
            job_dict['state'] = job_dict['state'].value
        elif hasattr(job_dict['state'], 'name'):
            job_dict['state'] = job_dict['state'].name.lower()
            
        # Ensure all values are JSON serializable
        for key, value in job_dict.items():
            if value is None:
                continue
            if isinstance(value, (int, float, str, bool)):
                continue
            if hasattr(value, 'isoformat'):
                job_dict[key] = value.isoformat()
            else:
                job_dict[key] = str(value)
                
        return job_dict
        
    except Exception as e:
        logger.error(f"Error in job_to_response: {str(e)}")
        logger.error(traceback.format_exc())
        return None

# API Endpoints
@app.get("/health", response_model=HealthCheck)
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "version": "0.1.0",
        "timestamp": datetime.utcnow().isoformat()
    }

@app.post("/jobs/", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(job_data: JobCreate):
    """Create a new job."""
    try:
        logger.info(f"Creating new job: {job_data}")
        
        # Create job with only the parameters that Job class accepts
        job = Job(
            id=job_data.id,
            command=job_data.command,
            max_retries=job_data.max_retries
        )
        
        storage.add_job(job)
        logger.info(f"Job created: {job.id}")
        
        # Convert job to response format
        response_data = job_to_response(job)
        if response_data is None:
            raise HTTPException(
                status_code=500,
                detail="Failed to create job response"
            )
            
        return response_data
        
    except ValueError as e:
        logger.error(f"Validation error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating job: {str(e)}")
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.get("/jobs/", response_model=List[JobResponse])
async def list_jobs(
    state: Optional[str] = Query(None, description="Filter jobs by state"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of jobs to return")
):
    """List all jobs, optionally filtered by state."""
    try:
        logger.info(f"Listing jobs with state={state}, limit={limit}")
        
        # Get all jobs first
        try:
            jobs = storage.get_all_jobs()
            logger.info(f"Retrieved {len(jobs)} total jobs from storage")
        except Exception as e:
            logger.error(f"Error getting jobs from storage: {str(e)}")
            logger.error(traceback.format_exc())
            raise HTTPException(
                status_code=500,
                detail=f"Error retrieving jobs: {str(e)}"
            )
        
        # Convert jobs to response format and filter by state
        result = []
        for job in jobs:
            try:
                if job is None:
                    continue
                    
                job_dict = job_to_response(job)
                if job_dict:
                    # If state filter is provided, check if job matches
                    if state:
                        job_state = getattr(job, 'state', '')
                        if hasattr(job_state, 'value'):
                            job_state = job_state.value
                        elif hasattr(job_state, 'name'):
                            job_state = job_state.name.lower()
                            
                        if str(job_state).lower() == state.lower():
                            result.append(job_dict)
                    else:
                        result.append(job_dict)
                        
            except Exception as e:
                logger.error(f"Error processing job: {str(e)}")
                logger.error(traceback.format_exc())
                continue
        
        # Apply limit after filtering
        result = result[:limit]
        logger.info(f"Returning {len(result)} jobs after filtering")
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in list_jobs: {str(e)}")
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(job_id: str):
    """Get a specific job by ID."""
    try:
        job = storage.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
            
        response_data = job_to_response(job)
        if response_data is None:
            raise HTTPException(
                status_code=500,
                detail="Failed to create job response"
            )
            
        return response_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting job {job_id}: {str(e)}")
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving job: {str(e)}"
        )

@app.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(job_id: str):
    """Delete a job by ID."""
    try:
        if not storage.delete_job(job_id):
            raise HTTPException(status_code=404, detail="Job not found")
        return None
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting job {job_id}: {str(e)}")
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail=f"Error deleting job: {str(e)}"
        )

# State-specific endpoints
@app.get("/jobs/pending", response_model=List[JobResponse])
async def list_pending_jobs(limit: int = Query(100, ge=1, le=1000)):
    """List all pending jobs."""
    return await list_jobs(state=JobState.PENDING.value, limit=limit)

@app.get("/jobs/completed", response_model=List[JobResponse])
async def list_completed_jobs(limit: int = Query(100, ge=1, le=1000)):
    """List all completed jobs."""
    return await list_jobs(state=JobState.COMPLETED.value, limit=limit)

@app.get("/jobs/failed", response_model=List[JobResponse])
async def list_failed_jobs(limit: int = Query(100, ge=1, le=1000)):
    """List all failed jobs."""
    return await list_jobs(state=JobState.FAILED.value, limit=limit)

@app.get("/jobs/dead", response_model=List[JobResponse])
async def list_dead_jobs(limit: int = Query(100, ge=1, le=1000)):
    """List all dead jobs."""
    return await list_jobs(state=JobState.DEAD.value, limit=limit)

@app.get("/jobs/processing", response_model=List[JobResponse])
async def list_processing_jobs(limit: int = Query(100, ge=1, le=1000)):
    """List all processing jobs."""
    return await list_jobs(state=JobState.PROCESSING.value, limit=limit)

@app.get("/stats/")
async def get_stats():
    """Get queue statistics."""
    try:
        jobs = storage.get_all_jobs()
        stats = {
            "total_jobs": len(jobs),
            "pending": len([j for j in jobs if getattr(j, 'state', '') == JobState.PENDING.value]),
            "processing": len([j for j in jobs if getattr(j, 'state', '') == JobState.PROCESSING.value]),
            "completed": len([j for j in jobs if getattr(j, 'state', '') == JobState.COMPLETED.value]),
            "failed": len([j for j in jobs if getattr(j, 'state', '') == JobState.FAILED.value]),
            "dead": len([j for j in jobs if getattr(j, 'state', '') == JobState.DEAD.value]),
            "timestamp": datetime.utcnow().isoformat()
        }
        return stats
    except Exception as e:
        logger.error(f"Error getting stats: {str(e)}")
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving statistics: {str(e)}"
        )

def run_server(host: str = "0.0.0.0", port: int = 8001):
    """Run the API server."""
    import uvicorn
    logger.info(f"Starting QueueCTL API server on {host}:{port}")
    uvicorn.run(app, host=host, port=port)

if __name__ == "__main__":
    run_server()