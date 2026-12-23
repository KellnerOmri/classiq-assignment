import logging
import os
import uuid

from celery_app import celery_app
from qiskit import transpile
from qiskit.qasm3 import loads
from qiskit_aer import AerSimulator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://postgres:postgres@postgres:5432/classiq"
)
NUM_SHOTS = 1024

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def _update_task(task_id: str, status: str, result=None, error=None):
    from task_model import Task

    db = SessionLocal()
    try:
        task = db.query(Task).filter(Task.id == uuid.UUID(task_id)).first()
        if task:
            task.status = status
            task.result = result
            task.error = error
            db.commit()
    finally:
        db.close()


@celery_app.task(
    name="worker.tasks.execute_quantum_circuit",
    bind=True,
    max_retries=3,
    default_retry_delay=10,
)
def execute_quantum_circuit(self, task_id: str):
    logger.info("Processing task %s", task_id)
    _update_task(task_id, "processing")

    try:
        from task_model import Task

        db = SessionLocal()
        try:
            task = db.query(Task).filter(Task.id == uuid.UUID(task_id)).first()
            if not task:
                logger.error("Task %s not found in database", task_id)
                return
            qasm_str = task.qasm_input
        finally:
            db.close()

        qc = loads(qasm_str)
        simulator = AerSimulator()
        qc_transpiled = transpile(qc, simulator)
        job = simulator.run(qc_transpiled, shots=NUM_SHOTS)
        counts = job.result().get_counts()
        result = {str(k): v for k, v in counts.items()}

        _update_task(task_id, "completed", result=result)
        logger.info("Task %s completed: %s", task_id, result)

    except Exception as exc:
        logger.exception("Task %s failed", task_id)
        _update_task(task_id, "failed", error=str(exc))
        raise self.retry(exc=exc)
