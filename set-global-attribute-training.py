#!/usr/bin/env python3

import argparse
import json
import os
import re
import sys
import requests


# MAIN
parser = argparse.ArgumentParser(description="Set the training attribute on your tasks",
                                 epilog="For more info on attribute training, see http://habitica.wikia.com/wiki/Automatic_Allocation")
parser.add_argument('-a', '--attribute',
                    required=True,
                    choices=['str', 'int', 'con', 'per'],
                    help='Attribute to train')
parser.add_argument('-u', '--user-id',
                    help='From https://habitica.com/#/options/settings/api\n \
                    default: environment variable HAB_API_USER')
parser.add_argument('-k', '--api-token',
                    help='From https://habitica.com/#/options/settings/api\n \
                    default: environment variable HAB_API_TOKEN')
parser.add_argument('--baseurl',
                    type=str, default="https://habitica.com",
                    help='API server (default: https://habitica.com)')
if len(sys.argv) == 1:
    parser.print_help()
    sys.exit()
args = parser.parse_args()
args.baseurl += "/api/v3/"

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
new_attr = {"attribute": args.attribute}

# Get tasks
req = requests.get(args.baseurl + "tasks/user", headers=headers, timeout=10)
if req.status_code == 404:
    print("You have no tasks")
    sys.exit(0)
api_response = req.json()
if not req.ok or not api_response.get('success', False):
    print(f"Habitica API error: {api_response.get('error', req.status_code)}: "
          f"{api_response.get('message', req.reason)}", file=sys.stderr)
    sys.exit(1)

# Update tasks
for task in api_response.get('data', []):
    update_req = requests.put(args.baseurl + "tasks/" + task['id'], headers=headers, timeout=10, data=json.dumps(new_attr))
    update_response = update_req.json()
    if not update_req.ok or not update_response.get('success', False):
        print(f"Habitica API error: {update_response.get('error', update_req.status_code)}: "
              f"{update_response.get('message', update_req.reason)}", file=sys.stderr)
        sys.exit(1)
