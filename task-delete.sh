#!/usr/bin/env bash

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 TASK_ID" >&2
  exit 2
fi

if [[ -z "${HAB_API_USER:-}" || -z "${HAB_API_TOKEN:-}" ]]; then
  echo "HAB_API_USER and HAB_API_TOKEN must be set" >&2
  exit 1
fi

curl -X DELETE \
  -H "x-api-key: $HAB_API_TOKEN" \
  -H "x-api-user: $HAB_API_USER" \
  -H "x-client: $HAB_API_USER-habitica-scripts" \
  -H "Content-Type: application/json" \
  "https://habitica.com/api/v3/tasks/$1"
