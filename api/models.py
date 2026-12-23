from pydantic import BaseModel, Field


class TaskSubmitRequest(BaseModel):
    qc: str = Field(..., description="Serialized quantum circuit in QASM3 format")


class TaskSubmitResponse(BaseModel):
    task_id: str
    message: str


class TaskResultResponse(BaseModel):
    status: str
    result: dict | None = None
    message: str | None = None
