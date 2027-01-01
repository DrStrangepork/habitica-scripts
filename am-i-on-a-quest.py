#!/usr/bin/env python3

import argparse
import os
import re
import sys
import requests


# MAIN
parser = argparse.ArgumentParser(description="Are you on a quest with your party? Returns \"Yes\" or \"No\"")
parser.add_argument('-e', '--error-code',
                    action='store_true',
                    help='Returns 0 for an active quest, 1 for no quest, or 2 for no party/API error')
parser.add_argument('-u', '--user-id',
                    help='From https://habitica.com/#/options/settings/api\n \
                    default: environment variable HAB_API_USER')
parser.add_argument('-k', '--api-token',
                    help='From https://habitica.com/#/options/settings/api\n \
                    default: environment variable HAB_API_TOKEN')
parser.add_argument('--baseurl',
                    type=str, default="https://habitica.com",
                    help='API server (default: https://habitica.com)')
args = parser.parse_args()
args.baseurl += "/api/v3/groups/party"

try:
    if args.user_id is None:
        args.user_id = os.environ['HAB_API_USER']
    if not re.match(r'^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$', args.user_id, re.IGNORECASE):
        print(f"Invalid User ID: '{args.user_id}'")
        sys.exit(1)
except KeyError:
    print("User ID must be set by the -u/--user-id option or by setting the environment variable 'HAB_API_USER'")
    sys.exit(1)

try:
    if args.api_token is None:
        args.api_token = os.environ['HAB_API_TOKEN']
    if not re.match(r'^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$', args.api_token, re.IGNORECASE):
        print(f"Invalid API Token: '{args.api_token}'")
        sys.exit(1)
except KeyError:
    print("API Token must be set by the -k/--api-token option or by setting the environment variable 'HAB_API_TOKEN'")
    sys.exit(1)


headers = {"x-api-user": args.user_id, "x-api-key": args.api_token,
           "x-client": f"{args.user_id}-habitica-scripts", "Content-Type": "application/json"}

req = requests.get(args.baseurl, headers=headers, timeout=10)
response = req.json()

if req.status_code == 404 and "Group not found" in response.get('message', ''):
    if not args.error_code:
        print("Not in a party")
    sys.exit(2)
elif not req.ok or not response.get('success', False):
    print(f"Habitica API error: {response.get('error', req.status_code)}: "
          f"{response.get('message', req.reason)}", file=sys.stderr)
    sys.exit(2)
else:
    active_quest = response['data']['quest']['active']

if active_quest:
    if args.error_code:
        sys.exit(0)
    else:
        print("Yes")
else:
    if args.error_code:
        sys.exit(1)
    else:
        print("No")
