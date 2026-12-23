# Quantum Circuit Execution API

A production-level system for asynchronous quantum circuit execution via REST API.

## Architecture

```
┌──────────┐    ┌───────┐    ┌────────┐    ┌────────────┐
│  Client   │───▶│  API  │───▶│ Redis  │───▶│   Worker   │
│ (curl/..) │    │FastAPI│    │ Queue  │    │  (Celery)  │
└──────────┘    └───┬───┘    └────────┘    └─────┬──────┘
                    │                            │
                    │       ┌────────────┐       │
                    └───────▶ PostgreSQL ◀───────┘
                            └────────────┘
```

**Components:**

| Service    | Role                                                                 |
|------------|----------------------------------------------------------------------|
| API        | FastAPI server — accepts circuits, returns task IDs, serves results   |
| Worker     | Celery worker — picks tasks from Redis, runs Qiskit simulation       |
| Redis      | Message broker — task queue with delivery guarantees                  |
| PostgreSQL | Persistent storage — task state survives restarts                    |

### Design Decisions

1. **Task integrity**: Tasks are persisted to PostgreSQL *before* being dispatched to the queue. If the broker fails, the task record still exists. Celery is configured with `acks_late=True` and `reject_on_worker_lost=True` — if a worker crashes mid-execution, the message returns to the queue for retry.

2. **Separation of API and Worker**: The API server and worker are separate containers with independent scaling. You can run multiple worker replicas to increase throughput without touching the API.

3. **PostgreSQL over Redis for results**: While Celery can store results in Redis, PostgreSQL provides durable storage that survives Redis restarts and supports querying task history.

4. **Retry logic**: Failed tasks are retried up to 3 times with a 10-second delay between attempts.

## Quick Start

```bash
docker-compose up --build
```

The API is available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

## Usage

**Submit a quantum circuit:**

```bash
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "qc": "OPENQASM 3.0;\ninclude \"stdgates.inc\";\nqubit[2] q;\nbit[2] c;\nh q[0];\ncx q[0], q[1];\nc = measure q;"
  }'
```

Response:
```json
{"task_id": "550e8400-e29b-41d4-a716-446655440000", "message": "Task submitted successfully."}
```

**Check task status:**

```bash
curl http://localhost:8000/tasks/550e8400-e29b-41d4-a716-446655440000
```

Response (completed):
```json
{"status": "completed", "result": {"00": 512, "11": 512}}
```

## Running Tests

With the system running:

```bash
pip install -r tests/requirements.txt
pytest tests/ -v
```

## Project Structure

```
├── api/
│   ├── Dockerfile
│   ├── main.py           # FastAPI endpoints
│   ├── models.py          # Pydantic request/response schemas
│   ├── task_models.py     # SQLAlchemy ORM model
│   ├── database.py        # DB engine and session
│   └── config.py          # Environment-based settings
├── worker/
│   ├── Dockerfile
│   ├── celery_app.py      # Celery configuration
│   ├── tasks.py           # Quantum circuit execution task
│   └── task_model.py      # SQLAlchemy ORM model (shared schema)
├── tests/
│   ├── conftest.py        # Fixtures and sample QASM3
│   └── test_integration.py
├── docker-compose.yml
└── README.md
```

## Tech Stack

- **Python 3.11** / **FastAPI** — async-capable web framework with auto-generated OpenAPI docs
- **Celery** — distributed task queue with retry and acknowledgment guarantees
- **Redis** — high-performance message broker
- **PostgreSQL** — durable task persistence
- **Qiskit + Aer** — quantum circuit simulation
- **Docker Compose** — single-command orchestration
