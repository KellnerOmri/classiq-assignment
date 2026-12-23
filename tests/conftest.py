import os
import time

import pytest
import requests

API_URL = os.getenv("API_URL", "http://localhost:8000")


@pytest.fixture(scope="session")
def api_url():
    return API_URL


@pytest.fixture(scope="session", autouse=True)
def wait_for_api(api_url):
    for _ in range(30):
        try:
            resp = requests.get(f"{api_url}/docs")
            if resp.status_code == 200:
                return
        except requests.ConnectionError:
            pass
        time.sleep(2)
    pytest.fail("API did not become available within 60 seconds")


SAMPLE_QASM3 = """OPENQASM 3.0;
include "stdgates.inc";
qubit[2] q;
bit[2] c;
h q[0];
cx q[0], q[1];
c = measure q;
"""
