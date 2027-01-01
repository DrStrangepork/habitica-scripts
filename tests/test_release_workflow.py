import json
import os
import subprocess
import textwrap
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("labels", "expected_tag"),
    [
        (["release:major"], "v2.0.0"),
        (["release:minor", "not release:major"], "v1.3.0"),
        (["release:patch", "release:minor extra"], "v1.2.4"),
        (["release:patch", "release:patch"], "v1.2.4"),
        (["not release:major"], None),
        (["release:major", "release:minor"], None),
        ([], None),
    ],
)
def test_release_label_matching(labels, expected_tag):
    workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/release.yml").read_text()
    script = textwrap.dedent(workflow.split("        run: |\n", 1)[1])
    mocks = """
gh() {
  if [[ "$1" == api ]]; then
    jq -r "$6" <<< "$LABELS_JSON"
  else
    printf 'gh %s\\n' "$*"
  fi
}
git() {
  if [[ "$1" == describe ]]; then
    echo v1.2.3
  else
    printf 'git %s\\n' "$*"
  fi
}
"""
    env = {
        **os.environ,
        "GITHUB_REPOSITORY": "owner/repo",
        "TESTED_SHA": "tested",
        "LABELS_JSON": json.dumps([{"labels": [{"name": label} for label in labels]}]),
    }
    result = subprocess.run(
        ["bash", "-c", mocks + script],
        capture_output=True,
        env=env,
        text=True,
        check=False,
    )

    if expected_tag is None:
        assert result.returncode != 0
        assert "exactly one release label" in result.stderr
        assert "git tag" not in result.stdout
    else:
        assert result.returncode == 0, result.stderr
        assert f"git tag -a {expected_tag} -m Release {expected_tag}" in result.stdout
        assert f"gh release create {expected_tag}" in result.stdout
