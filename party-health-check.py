#!/usr/bin/env python3

import argparse
import os
import re
import sys
import requests


# MAIN
parser = argparse.ArgumentParser(description="Checks the health of all party members and casts Blessing until all members are above a given threshold")
parser.add_argument('-p', '--hp', '--hitpoints', metavar='[1..49]',
                    type=int, choices=range(1, 50), default=30,
                    help='Minimum HP for all party members (default=30)')
parser.add_argument('-q', '--quiet',
                    action='store_true', default=False,
                    help='quiet (no output)')
parser.add_argument('-v', '--verbose',
                    action='store_true', default=False,
                    help='verbose output')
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

req = requests.get(args.baseurl + "groups/party/members", headers=headers, timeout=10)
party_response = req.json()
if req.status_code == 404 and "Group not found" in party_response.get('message', ''):
    print("You are not in a party")
    sys.exit(0)
elif not req.ok or not party_response.get('success', False):
    print(f"Habitica API error: {party_response.get('error', req.status_code)}: "
          f"{party_response.get('message', req.reason)}", file=sys.stderr)
    sys.exit(1)

user_req = requests.get(args.baseurl + "user", headers=headers, timeout=10)
user_response = user_req.json()
if not user_req.ok or not user_response.get('success', False):
    print(f"Habitica API error: {user_response.get('error', user_req.status_code)}: "
          f"{user_response.get('message', user_req.reason)}", file=sys.stderr)
    sys.exit(1)
if user_response.get('data', {}).get('stats', {}).get('class') != "healer":
    print("Blessing is only available to Healers", file=sys.stderr)
    sys.exit(1)

for member in party_response['data']:
    mem_req = requests.get(args.baseurl + "members/" + member['id'], headers=headers, timeout=10)
    mem_response = mem_req.json()
    if not mem_req.ok or not mem_response.get('success', False):
        print(f"Habitica API error: {mem_response.get('error', mem_req.status_code)}: "
              f"{mem_response.get('message', mem_req.reason)}", file=sys.stderr)
        sys.exit(1)
    member_hp = mem_response.get('data', {}).get('stats', {}).get('hp')
    if member_hp is None:
        print(f"Habitica API error: malformed member response - stats.hp missing", file=sys.stderr)
        sys.exit(1)
    if args.verbose or (not args.quiet and member_hp < args.hp):
        try:
            print(f"{member['profile']['name']}: {member_hp}")
        except UnicodeEncodeError:
            print(f"{member['id']}: {member_hp}")
    while member_hp < args.hp:
        cast_req = requests.post(
            args.baseurl + "user/class/cast/healAll",
            headers=headers,
            timeout=10,
        )
        cast_response = cast_req.json()
        if not cast_req.ok or not cast_response.get('success', False):
            print(f"Habitica API error: {cast_response.get('error', cast_req.status_code)}: "
                  f"{cast_response.get('message', cast_req.reason)}", file=sys.stderr)
            sys.exit(1)
        mem_req = requests.get(args.baseurl + "members/" + member['id'], headers=headers, timeout=10)
        mem_response = mem_req.json()
        if not mem_req.ok or not mem_response.get('success', False):
            print(f"Habitica API error: {mem_response.get('error', mem_req.status_code)}: "
                  f"{mem_response.get('message', mem_req.reason)}", file=sys.stderr)
            sys.exit(1)
        member_hp = mem_response.get('data', {}).get('stats', {}).get('hp')
        if member_hp is None:
            print(f"Habitica API error: malformed member response - stats.hp missing", file=sys.stderr)
            sys.exit(1)
        if not args.quiet:
            print(f"{member['profile']['name']}: {member_hp}")
