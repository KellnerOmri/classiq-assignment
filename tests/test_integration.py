import time
import uuid

import requests

from conftest import SAMPLE_QASM3


def test_submit_task(api_url):
    resp = requests.post(f"{api_url}/tasks", json={"qc": SAMPLE_QASM3})
    assert resp.status_code == 201
    data = resp.json()
    assert "task_id" in data
    assert data["message"] == "Task submitted successfully."


def test_get_task_not_found(api_url):
    fake_id = str(uuid.uuid4())
    resp = requests.get(f"{api_url}/tasks/{fake_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "error"
    assert data["message"] == "Task not found."


def test_submit_empty_circuit(api_url):
    resp = requests.post(f"{api_url}/tasks", json={"qc": ""})
    assert resp.status_code == 400


def test_submit_missing_field(api_url):
    resp = requests.post(f"{api_url}/tasks", json={"wrong_field": "data"})
    assert resp.status_code == 422


def test_invalid_task_id_format(api_url):
    resp = requests.get(f"{api_url}/tasks/not-a-uuid")
    assert resp.status_code == 400


def test_full_lifecycle(api_url):
    """Submit a task, poll until completed, verify result."""
    resp = requests.post(f"{api_url}/tasks", json={"qc": SAMPLE_QASM3})
    assert resp.status_code == 201
    task_id = resp.json()["task_id"]

    for _ in range(60):
        resp = requests.get(f"{api_url}/tasks/{task_id}")
        assert resp.status_code == 200
        data = resp.json()

        if data["status"] == "completed":
            assert "result" in data
            assert isinstance(data["result"], dict)
            total_shots = sum(data["result"].values())
            assert total_shots == 1024
            return

        if data["status"] == "failed":
            raise AssertionError(f"Task failed: {data.get('message')}")

        time.sleep(2)

    raise AssertionError("Task did not complete within 120 seconds")


def test_multiple_tasks(api_url):
    """Submit multiple tasks and verify all complete."""
    task_ids = []
    for _ in range(3):
        resp = requests.post(f"{api_url}/tasks", json={"qc": SAMPLE_QASM3})
        assert resp.status_code == 201
        task_ids.append(resp.json()["task_id"])

    for task_id in task_ids:
        for _ in range(60):
            resp = requests.get(f"{api_url}/tasks/{task_id}")
            data = resp.json()
            if data["status"] == "completed":
                assert sum(data["result"].values()) == 1024
                break
            time.sleep(2)
        else:
            raise AssertionError(f"Task {task_id} did not complete")
