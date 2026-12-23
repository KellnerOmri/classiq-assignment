import logging
import uuid

from celery import Celery
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session

from config import settings
from database import Base, engine, get_db
from models import TaskSubmitRequest, TaskSubmitResponse, TaskResultResponse
from task_models import Task

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Quantum Circuit Execution API", version="1.0.0")

celery_app = Celery("worker", broker=settings.REDIS_URL)


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables created")


@app.post("/tasks", response_model=TaskSubmitResponse, status_code=201)
def submit_task(request: TaskSubmitRequest, db: Session = Depends(get_db)):
    if not request.qc or not request.qc.strip():
        raise HTTPException(status_code=400, detail="Quantum circuit string cannot be empty")

    task_id = uuid.uuid4()
    task = Task(id=task_id, status="pending", qasm_input=request.qc)
    db.add(task)
    db.commit()
    logger.info("Task %s saved to database", task_id)

    celery_app.send_task("worker.tasks.execute_quantum_circuit", args=[str(task_id)])
    logger.info("Task %s dispatched to worker queue", task_id)

    return TaskSubmitResponse(
        task_id=str(task_id),
        message="Task submitted successfully.",
    )


@app.get("/tasks/{task_id}", response_model=TaskResultResponse)
def get_task(task_id: str, db: Session = Depends(get_db)):
    try:
        parsed_id = uuid.UUID(task_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid task ID format")

    task = db.query(Task).filter(Task.id == parsed_id).first()
    if not task:
        return TaskResultResponse(status="error", message="Task not found.")

    if task.status == "completed":
        return TaskResultResponse(status="completed", result=task.result)

    if task.status == "failed":
        return TaskResultResponse(
            status="failed", message=task.error or "Task execution failed."
        )

    return TaskResultResponse(status="pending", message="Task is still in progress.")
