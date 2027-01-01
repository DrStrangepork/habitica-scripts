#!/usr/bin/env python3

import argparse
import json
import os
import re
import sys
from pathlib import Path
import requests


# MAIN
parser = argparse.ArgumentParser(description="Dumps group data to a file group-data.json in the current directory")
parser.add_argument('-g', '--group-id',
                    type=str, default="party",
                    help='Group ID (default: party)')
parser.add_argument('-o', '--outfile',
                    type=Path, default=Path("group-data.json"),
                    help='JSON data file (default: group-data.json)')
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
args.baseurl += "/api/v3/groups/"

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

req = requests.get(args.baseurl + args.group_id, headers=headers, timeout=10)
if req.reason == 'Not Found':
    print(f"You are not in group '{args.group_id}'")
    sys.exit(0)

if str(args.outfile) == '-':
    json.dump(req.json(), sys.stdout, separators=(',', ':'), sort_keys=True)
    print()
else:
    with args.outfile.open('w', encoding='utf-8') as outfile:
        json.dump(req.json(), outfile, separators=(',', ':'), sort_keys=True)
