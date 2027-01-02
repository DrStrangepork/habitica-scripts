import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from datetime import date, timedelta
from typing import Any

import pytest
from dotenv import load_dotenv


REPOSITORY = Path(__file__).resolve().parents[1]
load_dotenv(REPOSITORY / ".env", override=True)
USER_ID = os.environ.get("HAB_API_USER") or "00000000-0000-0000-0000-000000000000"
API_TOKEN = os.environ.get("HAB_API_TOKEN") or "11111111-1111-1111-1111-111111111111"
RUN_LIVE_API_TESTS = (
    os.environ.get("RUN_LIVE_API_TESTS") == "true"
    and bool(os.environ.get("HAB_API_USER"))
    and bool(os.environ.get("HAB_API_TOKEN"))
)


class ApiServer:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.requests = []
        test_server = self

        class Handler(BaseHTTPRequestHandler):
            def respond(self):
                status, payload = next(test_server.responses)
                length = int(self.headers.get("Content-Length", "0"))
                raw_body = self.rfile.read(length).decode() if length else ""
                body = json.loads(raw_body) if raw_body else None
                test_server.requests.append({
                    "method": self.command,
                    "path": self.path,
                    "headers": self.headers,
                    "body": body,
                })
                body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
                self.send_response(status)
                content_type = "text/plain" if isinstance(payload, bytes) else "application/json"
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format, *args):
                del format, args

            do_GET = respond
            do_POST = respond
            do_PUT = respond
            do_DELETE = respond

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
    assert server.requests[0]["path"] == "/api/v3/groups/party"
    assert server.requests[0]["headers"]["x-client"] == f"{USER_ID}-habitica-scripts"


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
    assert server.requests[0]["path"] == "/api/v3/user"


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


@pytest.mark.skipif(not RUN_LIVE_API_TESTS, reason="live API testing is not enabled")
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


def test_30_day_creates_daily_and_all_scheduled_todos():
    responses = [(200, {"id": str(index), "text": "created", "type": "task"})
                 for index in range(31)]
    with ApiServer(responses) as server:
        result = run_script("30-day.py", *authenticated_arguments(server.base_url))

    assert result.returncode == 0
    assert len(server.requests) == 31
    assert all(request["path"] == "/api/v3/tasks/user" for request in server.requests)
    daily = server.requests[0]["body"]
    assert daily["type"] == "daily"
    assert daily["text"] == "30-Day Ab/Squat Challenge"
    todo_bodies = [request["body"] for request in server.requests[1:]]
    assert all(body["type"] == "todo" for body in todo_bodies)
    assert {body["text"].split()[-1] for body in todo_bodies} == {
        f"{day:02}" for day in range(1, 31)
    }


def test_autoforward_missed_dailys_updates_only_eligible_task():
    today_index = date.today().isoweekday() % 7
    day_names = ("su", "m", "t", "w", "th", "f", "s")
    today = day_names[today_index]
    yesterday = day_names[today_index - 1]
    eligible: dict[str, Any] = {
        "id": "eligible",
        "text": "Exercise",
        "tags": ["tag-id"],
        "repeat": {name: False for name in day_names},
        "streak": 0,
    }
    eligible["repeat"][yesterday] = True
    already_due_today = {
        **eligible,
        "id": "today",
        "repeat": {**eligible["repeat"], today: True},
    }
    responses = [
        (200, {"success": True, "data": [{"id": "tag-id", "name": "auto-forward"}]}),
        (200, {"success": True, "data": {"preferences": {"sleep": False}}}),
        (200, {"success": True, "data": [eligible, already_due_today]}),
        (200, {"success": True}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "autoforward-missed-dailys.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 0
    mutations = [request for request in server.requests if request["method"] == "PUT"]
    assert [request["path"] for request in mutations] == ["/api/v3/tasks/eligible"]
    assert mutations[0]["body"]["repeat"][today] is True
    assert mutations[0]["body"]["text"] == "Exercise AUTO-FORWARDED"


def test_cast_party_skills_casts_requested_class_skills():
    responses = [
        (200, {"success": True, "data": {"stats": {"class": "mage"}}}),
        (200, {"success": True}),
        (200, {"success": True}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "cast-party-skills.py",
            "--cast", "all",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 0
    assert [(request["method"], request["path"]) for request in server.requests] == [
        ("GET", "/api/v3/user"),
        ("POST", "/api/v3/user/class/cast/earth"),
        ("POST", "/api/v3/user/class/cast/mpheal"),
    ]


def test_cast_party_spells_with_equip_casts_and_equip_for_quest():
    equipped = {
        "armor": "armor_old",
        "head": "head_old",
        "shield": "shield_old",
        "weapon": "weapon_old",
    }
    responses = [
        (200, {"success": True, "data": {"items": {"gear": {"equipped": equipped}}}}),
        *[(200, {"success": True, "data": {"gear": {"equipped": equipped}}})
          for _ in range(17)],
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "cast-party-spells-with-equip.py",
            "--cast", "blessing",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 0
    paths = [request["path"] for request in server.requests]
    assert "/api/v3/user/class/cast/healAll" in paths
    assert paths[-4:] == [
        "/api/v3/user/equip/equipped/armor_special_2",
        "/api/v3/user/equip/equipped/head_special_2",
        "/api/v3/user/equip/equipped/shield_special_goldenknight",
        "/api/v3/user/equip/equipped/weapon_special_2",
    ]


def test_feed_pets_feeds_matching_pet_but_not_existing_mount():
    items = {
        "food": {"Meat": 1},
        "pets": {"Wolf-Base": 5, "Tiger-Base": 10},
        "mounts": {"Wolf-Base": True},
    }
    responses = [
        (200, {"success": True, "data": {"items": items}}),
        (200, {"success": True, "data": 0, "message": "Tiger became a mount"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "feed-pets.py", *authenticated_arguments(server.base_url)
        )

    assert result.returncode == 0
    assert [(request["method"], request["path"]) for request in server.requests] == [
        ("GET", "/api/v3/user"),
        ("POST", "/api/v3/user/feed/Tiger-Base/Meat"),
    ]


@pytest.mark.parametrize(
    ("script", "endpoint", "outfile_option"),
    [
        ("get-group-data.py", "/api/v3/groups/party", "--outfile"),
        ("get-tasks.py", "/api/v3/tasks/user", "--outfile"),
        ("get-user-data.py", "/api/v3/user", "--outfile"),
    ],
)
def test_get_scripts_write_response_content(tmp_path, script, endpoint, outfile_option):
    payload = {"success": True, "data": {"id": "expected-content"}}
    outfile = tmp_path / "output.json"
    with ApiServer([(200, payload)]) as server:
        result = run_script(
            script,
            outfile_option, str(outfile),
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 0
    assert server.requests[0]["path"] == endpoint
    assert json.loads(outfile.read_text(encoding="utf-8")) == payload


@pytest.mark.parametrize(
    ("script", "endpoint"),
    [
        ("get-group-data.py", "/api/v3/groups/party"),
        ("get-tasks.py", "/api/v3/tasks/user"),
        ("get-user-data.py", "/api/v3/user"),
    ],
)
def test_get_scripts_write_stdout_when_outfile_is_dash(script, endpoint):
    payload = {"success": True, "data": {"id": "expected-content"}}
    with ApiServer([(200, payload)]) as server:
        result = run_script(
            script,
            "--outfile", "-",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 0
    assert json.loads(result.stdout) == payload
    assert server.requests[0]["path"] == endpoint
    assert not (REPOSITORY / "-").exists()


def test_get_last_loggedin_timestamp_prints_content():
    timestamp = "2027-01-01T12:34:56.000Z"
    payload = {"success": True, "data": {"auth": {"timestamps": {"loggedin": timestamp}}}}
    with ApiServer([(200, payload)]) as server:
        result = run_script(
            "get-last-loggedin-timestamp.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 0
    assert result.stdout.strip() == timestamp
    assert server.requests[0]["path"] == "/api/v3/user"


@pytest.mark.parametrize("sleeping", [True, False])
def test_go_to_sleep_only_posts_when_awake(sleeping):
    responses = [
        (200, {"success": True, "data": {"preferences": {"sleep": sleeping}}}),
        (200, {"success": True}),
    ]
    if sleeping:
        responses.pop()
    with ApiServer(responses) as server:
        result = run_script(
            "go-to-sleep.py", *authenticated_arguments(server.base_url)
        )

    assert result.returncode == 0
    assert [request["method"] for request in server.requests] == (
        ["GET"] if sleeping else ["GET", "POST"]
    )
    assert result.stdout.strip() == (
        "Already sleeping" if sleeping else "Now sleeping at the Inn"
    )


def test_habitica_backup_appends_export(tmp_path):
    database = tmp_path / "backup.json"
    database.write_text('[{"existing":true}]', encoding="utf-8")
    export = {"auth": {"local": {"username": "test"}}}
    with ApiServer([(200, export)]) as server:
        result = run_script(
            "habitica-backup.py",
            "--database", str(database),
            *authenticated_arguments(server.base_url + "/"),
        )

    assert result.returncode == 0
    records = json.loads(database.read_text(encoding="utf-8"))
    assert records[0] == {"existing": True}
    assert list(records[1].values()) == [export]
    assert server.requests[0]["path"] == "/export/userdata.json"


def test_party_health_check_casts_blessing_until_healthy():
    responses = [
        (200, {"success": True, "data": [{"id": "member-id", "profile": {"name": "Member"}}]}),
        (200, {"success": True, "data": {"stats": {"class": "healer"}}}),
        (200, {"success": True, "data": {"stats": {"hp": 20}}}),
        (200, {"success": True}),
        (200, {"success": True, "data": {"stats": {"hp": 35}}}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "party-health-check.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 0
    assert [(request["method"], request["path"]) for request in server.requests] == [
        ("GET", "/api/v3/groups/party/members"),
        ("GET", "/api/v3/user"),
        ("GET", "/api/v3/members/member-id"),
        ("POST", "/api/v3/user/class/cast/healAll"),
        ("GET", "/api/v3/members/member-id"),
    ]


def test_party_health_check_reports_not_in_party():
    response = {
        "success": False,
        "error": "NotFound",
        "message": "Group not found or you don't have access.",
    }
    with ApiServer([(404, response)]) as server:
        result = run_script(
            "party-health-check.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 0
    assert result.stdout.strip() == "You are not in a party"
    assert len(server.requests) == 1


def test_party_health_check_reports_unrelated_404():
    response = {
        "success": False,
        "error": "NotFound",
        "message": "Endpoint not found",
    }
    with ApiServer([(404, response)]) as server:
        result = run_script(
            "party-health-check.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert result.stderr.strip() == "Habitica API error: NotFound: Endpoint not found"


def test_party_health_check_requires_healer():
    responses = [
        (200, {"success": True, "data": []}),
        (200, {"success": True, "data": {"stats": {"class": "warrior"}}}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "party-health-check.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert result.stderr.strip() == "Blessing is only available to Healers"


def test_party_health_check_reports_user_lookup_error():
    responses = [
        (200, {"success": True, "data": []}),
        (401, {"success": False, "error": "NotAuthorized", "message": "Invalid credentials"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "party-health-check.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert result.stderr.strip() == (
        "Habitica API error: NotAuthorized: Invalid credentials"
    )


@pytest.mark.parametrize(
    ("error", "message"),
    [
        ("NotEnoughMana", "Not enough mana"),
        ("NotAuthorized", "You do not have access to this skill"),
    ],
)
def test_party_health_check_reports_cast_failures(error, message):
    responses = [
        (200, {"success": True, "data": [{"id": "member-id", "profile": {"name": "Member"}}]}),
        (200, {"success": True, "data": {"stats": {"class": "healer"}}}),
        (200, {"success": True, "data": {"stats": {"hp": 20}}}),
        (400, {"success": False, "error": error, "message": message}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "party-health-check.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert result.stderr.strip() == f"Habitica API error: {error}: {message}"


def test_push_todos_orders_and_moves_due_tasks():
    today = date.today()
    due_tasks = [
        {
            "id": "older-high-value",
            "text": "Older",
            "date": f"{today - timedelta(days=2)}T12:00:00.000Z",
            "value": 5,
        },
        {
            "id": "today-low-value",
            "text": "Today",
            "date": f"{today}T12:00:00.000Z",
            "value": 1,
        },
        {"id": "no-date", "text": "Undated", "date": None, "value": 10},
    ]
    responses = [
        (200, {"success": True, "data": due_tasks}),
        (200, {"success": True}),
        (200, {"success": True}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "push-todos-with-duedates-to-top.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 0
    assert [request["path"] for request in server.requests[1:]] == [
        "/api/v3/tasks/today-low-value/move/to/0",
        "/api/v3/tasks/older-high-value/move/to/0",
    ]


@pytest.mark.parametrize(
    ("script", "stat", "option"),
    [
        ("refill-health.py", "hp", "--hp"),
        ("refill-mana.py", "mp", "--mp"),
    ],
)
def test_refill_scripts_update_only_below_threshold(script, stat, option):
    responses = [
        (200, {"success": True, "data": {"stats": {stat: 10}}}),
        (200, {"success": True}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            script,
            option, "20",
            "--multiplier", "2",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 0
    assert [(request["method"], request["path"]) for request in server.requests] == [
        ("GET", "/api/v3/user"),
        ("PUT", "/api/v3/user"),
    ]
    assert server.requests[1]["body"] == {f"stats.{stat}": 20}


def test_set_global_attribute_training_updates_every_task():
    responses = [
        (200, {"success": True, "data": [{"id": "one"}, {"id": "two"}]}),
        (200, {"success": True}),
        (200, {"success": True}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "set-global-attribute-training.py",
            "--attribute", "int",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 0
    updates = server.requests[1:]
    assert [request["path"] for request in updates] == [
        "/api/v3/tasks/one",
        "/api/v3/tasks/two",
    ]
    assert all(request["body"] == {"attribute": "int"} for request in updates)


def test_party_quest_status_documents_its_unimplemented_state():
    source = (REPOSITORY / "party-quest-status.py").read_text(encoding="utf-8")

    with pytest.raises(SyntaxError):
        compile(source, "party-quest-status.py", "exec")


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


@pytest.mark.parametrize(
    ("script", "option"),
    [
        ("refill-health.py", "--hp"),
        ("refill-mana.py", "--mp"),
    ],
)
def test_refill_scripts_handle_api_error_without_data_key(script, option):
    """Test that refill scripts handle API errors gracefully without KeyError."""
    responses = [
        (400, {"success": False, "error": "BadRequest", "message": "Invalid request"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            script,
            option, "20",
            "--multiplier", "2",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error: BadRequest: Invalid request" in result.stderr
    assert len(server.requests) == 1


def test_cast_party_skills_handles_api_error_without_data_key():
    """Test that cast-party-skills handles API errors gracefully without KeyError."""
    responses = [
        (400, {"success": False, "error": "BadRequest", "message": "Invalid request"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "cast-party-skills.py",
            "--cast", "all",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "KeyError" not in result.stderr


def test_feed_pets_handles_api_error_without_data_key():
    """Test that feed-pets handles API errors gracefully without KeyError."""
    responses = [
        (400, {"success": False, "error": "BadRequest", "message": "Invalid request"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "feed-pets.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error: BadRequest: Invalid request" in result.stderr
    assert len(server.requests) == 1


def test_push_todos_handles_api_error_without_data_key():
    """Test that push-todos handles API errors gracefully without KeyError."""
    responses = [
        (200, {"success": False, "error": "BadRequest", "message": "Invalid request"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "push-todos-with-duedates-to-top.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error: BadRequest: Invalid request" in result.stderr
    assert len(server.requests) == 1


def test_set_global_attribute_training_handles_api_error_without_data_key():
    """Test that set-global-attribute-training handles API errors gracefully without KeyError."""
    responses = [
        (200, {"success": False, "error": "BadRequest", "message": "Invalid request"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "set-global-attribute-training.py",
            "--attribute", "int",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error: BadRequest: Invalid request" in result.stderr
    assert len(server.requests) == 1


def test_cast_party_spells_with_equip_handles_api_error_without_data_key():
    """Test that cast-party-spells-with-equip handles API errors gracefully without KeyError."""
    responses = [
        (400, {"success": False, "error": "BadRequest", "message": "Invalid request"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "cast-party-spells-with-equip.py",
            "--cast", "blessing",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "KeyError" not in result.stderr


def test_get_last_loggedin_timestamp_handles_api_error_without_data_key():
    """Test that get-last-loggedin-timestamp handles API errors gracefully without KeyError."""
    responses = [
        (400, {"success": False, "error": "BadRequest", "message": "Invalid request"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "get-last-loggedin-timestamp.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "KeyError" not in result.stderr


def test_go_to_sleep_handles_api_error_without_data_key():
    """Test that go-to-sleep handles API errors gracefully without KeyError."""
    responses = [
        (400, {"success": False, "error": "BadRequest", "message": "Invalid request"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "go-to-sleep.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "KeyError" not in result.stderr


def test_autoforward_missed_dailys_handles_api_error_without_data_key():
    """Test that autoforward-missed-dailys handles API errors gracefully without KeyError."""
    responses = [
        (200, {"success": False, "error": "BadRequest", "message": "Invalid request"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "autoforward-missed-dailys.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error: BadRequest: Invalid request" in result.stderr
    assert len(server.requests) == 1


def test_autoforward_missed_dailys_handles_non_json_404_for_no_tags():
    """Test that an empty 404 response is treated as having no tags."""
    with ApiServer([(404, b"")]) as server:
        result = run_script(
            "autoforward-missed-dailys.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 0
    assert "You have no tags" in result.stdout
    assert len(server.requests) == 1


def test_autoforward_missed_dailys_handles_non_json_404_for_no_dailys():
    """Test that an empty dailys 404 response exits without decoding JSON."""
    responses = [
        (200, {"success": True, "data": [{"id": "tag-id", "name": "auto-forward"}]}),
        (200, {"success": True, "data": {"preferences": {"sleep": False}}}),
        (404, b""),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "autoforward-missed-dailys.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 0
    assert "You have no dailys" in result.stdout
    assert len(server.requests) == 3


# Downstream validation tests

def test_refill_health_validates_put_response():
    """Test that refill-health validates the PUT response and reports API errors."""
    responses = [
        (200, {
            "success": True,
            "data": {
                "stats": {"hp": 15, "mp": 50, "exp": 0, "lvl": 1}
            }
        }),
        (400, {"success": False, "error": "BadRequest", "message": "Cannot update HP"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "refill-health.py",
            "--hp", "20",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error" in result.stderr


def test_refill_mana_validates_put_response():
    """Test that refill-mana validates the PUT response and reports API errors."""
    responses = [
        (200, {
            "success": True,
            "data": {
                "stats": {"hp": 50, "mp": 15, "exp": 0, "lvl": 1}
            }
        }),
        (400, {"success": False, "error": "BadRequest", "message": "Cannot update MP"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "refill-mana.py",
            "--mp", "20",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error" in result.stderr


def test_cast_party_skills_validates_skill_cast_response():
    """Test that cast-party-skills validates each skill-cast response."""
    responses = [
        (200, {
            "success": True,
            "data": {
                "stats": {"class": "mage", "mp": 50}
            }
        }),
        (400, {"success": False, "error": "BadRequest", "message": "Not enough mana"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "cast-party-skills.py",
            "--cast", "earth",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error" in result.stderr


def test_party_health_check_validates_member_response():
    """Test that party-health-check validates member response and reports errors."""
    responses = [
        (200, {
            "success": True,
            "data": [{"id": "member1", "profile": {"name": "Player1"}}]
        }),
        (400, {"success": False, "error": "BadRequest", "message": "Member not found"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "party-health-check.py",
            "--hp", "30",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error" in result.stderr


def test_feed_pets_validates_feed_response():
    """Test that feed-pets validates feed POST responses."""
    responses = [
        (200, {
            "success": True,
            "data": {
                "items": {
                    "food": {"Meat": 1, "Milk": 0},
                    "pets": {"BaseCat": 0, "BaseRooster": 0},
                    "mounts": {}
                }
            }
        }),
        (400, {"success": False, "error": "BadRequest", "message": "Cannot feed pet"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "feed-pets.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error" in result.stderr or "BadRequest" in result.stdout


def test_go_to_sleep_validates_sleep_post_response():
    """Test that go-to-sleep validates the POST response."""
    responses = [
        (200, {
            "success": True,
            "data": {
                "preferences": {"sleep": False}
            }
        }),
        (400, {"success": False, "error": "BadRequest", "message": "Cannot sleep"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "go-to-sleep.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error" in result.stderr


def test_push_todos_validates_move_response():
    """Test that push-todos validates each POST move response."""
    today = date.today().isoformat()
    responses = [
        (200, {
            "success": True,
            "data": [
                {
                    "id": "task1",
                    "text": "Todo with duedate",
                    "date": f"{today}T12:00:00.000Z",
                    "value": 10
                }
            ]
        }),
        (400, {"success": False, "error": "BadRequest", "message": "Cannot move task"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "push-todos-with-duedates-to-top.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error" in result.stderr


def test_set_global_attribute_validates_update_response():
    """Test that set-global-attribute-training validates each PUT response."""
    responses = [
        (200, {
            "success": True,
            "data": [
                {
                    "id": "task1",
                    "text": "Task 1",
                    "type": "todo",
                    "attribute": "str"
                }
            ]
        }),
        (400, {"success": False, "error": "BadRequest", "message": "Cannot update task"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "set-global-attribute-training.py",
            "--attribute", "str",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error" in result.stderr


def test_autoforward_validates_put_response():
    """Test that autoforward-missed-dailys validates PUT responses."""
    # The logic is: include if repeat[yesterday]==True AND streak==0 AND NOT repeat[today]
    # We need to match this condition
    import time
    days = ("su", "m", "t", "w", "th", "f", "s")
    daynum = int(time.strftime("%w"))
    today = days[daynum]
    yesterday = days[daynum - 1]

    repeat = {d: False for d in days}
    repeat[yesterday] = True  # Was active yesterday
    repeat[today] = False     # Not active today

    responses = [
        (200, {
            "success": True,
            "data": [
                {"id": "tag1", "name": "auto-forward"}
            ]
        }),
        (200, {
            "success": True,
            "data": {
                "preferences": {"sleep": False}
            }
        }),
        (200, {
            "success": True,
            "data": [
                {
                    "id": "daily1",
                    "text": "Daily task",
                    "tags": ["tag1"],
                    "repeat": repeat,
                    "streak": 0
                }
            ]
        }),
        (400, {"success": False, "error": "BadRequest", "message": "Cannot update daily"}),
    ]
    with ApiServer(responses) as server:
        result = run_script(
            "autoforward-missed-dailys.py",
            *authenticated_arguments(server.base_url),
        )

    assert result.returncode == 1
    assert "Habitica API error" in result.stderr
