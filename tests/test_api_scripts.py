import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest


REPOSITORY = Path(__file__).resolve().parents[1]
USER_ID = os.environ.get("HAB_API_USER", "00000000-0000-0000-0000-000000000000")
API_TOKEN = os.environ.get("HAB_API_TOKEN", "11111111-1111-1111-1111-111111111111")
HAS_LIVE_CREDENTIALS = bool(os.environ.get("HAB_API_USER") and os.environ.get("HAB_API_TOKEN"))


class ApiServer:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.requests = []
        test_server = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                test_server.requests.append((self.path, self.headers))
                status, payload = next(test_server.responses)
                body = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format, *args):
                del format, args

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        del exc_type, exc_value, traceback
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

    @property
    def base_url(self):
        return f"http://{self.server.server_name}:{self.server.server_port}"


def run_script(script, *arguments, env=None):
    return subprocess.run(
        [sys.executable, str(REPOSITORY / script), *arguments],
        cwd=REPOSITORY,
        capture_output=True,
        env=env,
        text=True,
        timeout=10,
        check=False,
    )


def authenticated_arguments(base_url):
    return (
        "--user-id", USER_ID,
        "--api-token", API_TOKEN,
        "--baseurl", base_url,
    )


@pytest.mark.parametrize(
    ("payload", "expected_output", "expected_code"),
    [
        ({"success": False, "error": "NotFound",
          "message": "Group not found or you don't have access."},
         "Not in a party", 2),
        ({"success": True, "data": {"quest": {"active": False}}},
         "No", 0),
        ({"success": True, "data": {"quest": {"active": True}}},
         "Yes", 0),
    ],
)
def test_quest_status(payload, expected_output, expected_code):
    status = 404 if not payload["success"] else 200
    with ApiServer([(status, payload)]) as server:
        result = run_script(
            "am-i-on-a-quest.py", *authenticated_arguments(server.base_url)
        )

    assert result.returncode == expected_code
    assert result.stdout.strip() == expected_output
    assert result.stderr == ""
    assert server.requests[0][0] == "/api/v3/groups/party"
    assert server.requests[0][1]["x-client"] == f"{USER_ID}-habitica-scripts"


def test_unrelated_404_is_reported_as_an_api_error():
    payload = {
        "success": False,
        "error": "NotFound",
        "message": "Endpoint not found",
    }
    with ApiServer([(404, payload)]) as server:
        result = run_script(
            "am-i-on-a-quest.py", *authenticated_arguments(server.base_url)
        )

    assert result.returncode == 2
    assert result.stdout == ""
    assert "Habitica API error: NotFound: Endpoint not found" in result.stderr


@pytest.mark.parametrize(
    ("sleeping", "expected_output"),
    [(True, "Yes"), (False, "No")],
)
def test_sleep_status(sleeping, expected_output):
    payload = {
        "success": True,
        "data": {"preferences": {"sleep": sleeping}},
    }
    with ApiServer([(200, payload)]) as server:
        result = run_script(
            "am-i-sleeping.py", *authenticated_arguments(server.base_url)
        )

    assert result.returncode == 0
    assert result.stdout.strip() == expected_output
    assert server.requests[0][0] == "/api/v3/user"


def test_api_error_does_not_raise_key_error():
    payload = {
        "success": False,
        "error": "BadRequest",
        "message": "Missing required header",
    }
    with ApiServer([(400, payload)]) as server:
        result = run_script(
            "am-i-sleeping.py", *authenticated_arguments(server.base_url)
        )

    assert result.returncode == 1
    assert "Habitica API error: BadRequest: Missing required header" in result.stderr
    assert "KeyError" not in result.stderr


@pytest.mark.skipif(not HAS_LIVE_CREDENTIALS, reason="Habitica repository secrets are unavailable")
def test_live_sleep_status():
    result = run_script("am-i-sleeping.py")

    assert result.returncode in (0, 1)
    assert result.stdout.strip() in ("Yes", "No")


def test_task_delete_uses_authenticated_v3_path(tmp_path):
    curl = tmp_path / "curl"
    curl.write_text("#!/usr/bin/env bash\nprintf '%s\\n' \"$@\"\n", encoding="utf-8")
    curl.chmod(0o755)
    env = os.environ.copy()
    env.update({
        "PATH": f"{tmp_path}:{env['PATH']}",
        "HAB_API_USER": USER_ID,
        "HAB_API_TOKEN": API_TOKEN,
    })

    result = subprocess.run(
        [str(REPOSITORY / "task-delete.sh"), "task-id"],
        cwd=REPOSITORY,
        capture_output=True,
        env=env,
        text=True,
        timeout=10,
        check=False,
    )

    assert result.returncode == 0
    assert f"x-client: {USER_ID}-habitica-scripts" in result.stdout
    assert "https://habitica.com/api/v3/tasks/task-id" in result.stdout


@pytest.mark.parametrize(
    "script",
    sorted(
        path.name
        for path in REPOSITORY.glob("*.py")
        if path.name != "party-quest-status.py"
    ),
)
def test_script_help_succeeds(script):
    result = run_script(script, "--help")

    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout.lower()
