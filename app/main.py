"""HTTP API. Jobs live in memory: replacing this with a real queue is your next step."""
import logging
import uuid

from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.agent import solve
from app.llm import chat
from app.sandbox import DockerRunner

app = FastAPI(title="agent-sandbox")
jobs: dict[str, dict] = {}


class JobRequest(BaseModel):
    task: str = Field(min_length=1, max_length=4000)
    tests: str = Field(min_length=1, max_length=4000)
    max_attempts: int = Field(default=3, ge=1, le=5)


def run_job(job_id: str, request: JobRequest) -> None:
    jobs[job_id]["status"] = "running"
    try:
        solution = solve(request.task, request.tests, chat, DockerRunner(), request.max_attempts)
        jobs[job_id].update(
            status="solved" if solution.solved else "failed",
            code=solution.code,
            attempts=solution.attempts,
        )
    except Exception:
        logging.exception("job %s crashed", job_id)
        jobs[job_id]["status"] = "error"


@app.post("/jobs", status_code=202)
def create_job(request: JobRequest, background: BackgroundTasks):
    job_id = uuid.uuid4().hex
    jobs[job_id] = {"id": job_id, "status": "queued"}
    background.add_task(run_job, job_id, request)
    return jobs[job_id]


@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "Job not found")
    return jobs[job_id]
