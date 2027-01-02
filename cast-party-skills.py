#!/usr/bin/env python3

import argparse
import os
import re
import sys
import requests


# MAIN
parser = argparse.ArgumentParser(description="Cast party skills",
                                 epilog="See https://apidoc.habitica.com/#api-User-UserCast for the key map of class skills")
parser.add_argument('-c', '--cast',
                    required=True,
                    choices=['all', 'both',
                             'earth', 'earthquake', 'mpheal', 'surge', 'etherealsurge',
                             'intimidate', 'intimidatinggaze', 'presence', 'valorousPresence',
                             'tools', 'toolsOfTrade', 'toolsofthetrade',
                             'blessing', 'healAll', 'protect', 'protectAura', 'protectiveaura'],
                    help='Spell(s) to cast')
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

req = requests.get(args.baseurl + "user", headers=headers, timeout=10)
api_response = req.json()
if not req.ok or not api_response.get('success', False):
    print(f"Habitica API error: {api_response.get('error', req.status_code)}: "
          f"{api_response.get('message', req.reason)}", file=sys.stderr)
    sys.exit(1)

user_class = api_response.get('data', {}).get('stats', {}).get('class', '')

if user_class == "mage":
    if args.cast not in ("all", "both", "earth", "earthquake", "mpheal", "etherealsurge"):
        print("Skill requested not available in character class")
        sys.exit(1)
    # Earthquake
    if args.cast in ("all", "both", "earth", "earthquake"):
        skill = requests.post(args.baseurl + "user/class/cast/earth", headers=headers, timeout=10)
        skill_response = skill.json()
        if not skill.ok or not skill_response.get('success', False):
            print(f"Habitica API error: {skill_response.get('error', skill.status_code)}: "
                  f"{skill_response.get('message', skill.reason)}", file=sys.stderr)
            sys.exit(1)
    # Ethereal Surge
    if args.cast in ("all", "both", "mpheal", "etherealsurge"):
        skill = requests.post(args.baseurl + "user/class/cast/mpheal", headers=headers, timeout=10)
        skill_response = skill.json()
        if not skill.ok or not skill_response.get('success', False):
            print(f"Habitica API error: {skill_response.get('error', skill.status_code)}: "
                  f"{skill_response.get('message', skill.reason)}", file=sys.stderr)
            sys.exit(1)
elif user_class == "warrior":
    if args.cast not in ("all", "both", "intimidate", "intimidatinggaze", "presence", "valorousPresence"):
        print("Skill requested not available in character class")
        sys.exit(1)
    # Intimidating Gaze
    if args.cast in ("all", "both", "intimidate", "intimidatinggaze"):
        skill = requests.post(args.baseurl + "user/class/cast/intimidate", headers=headers, timeout=10)
        skill_response = skill.json()
        if not skill.ok or not skill_response.get('success', False):
            print(f"Habitica API error: {skill_response.get('error', skill.status_code)}: "
                  f"{skill_response.get('message', skill.reason)}", file=sys.stderr)
            sys.exit(1)
    # Valorous Presence
    if args.cast in ("all", "both", "presence", "valorousPresence"):
        skill = requests.post(args.baseurl + "user/class/cast/valorousPresence", headers=headers, timeout=10)
        skill_response = skill.json()
        if not skill.ok or not skill_response.get('success', False):
            print(f"Habitica API error: {skill_response.get('error', skill.status_code)}: "
                  f"{skill_response.get('message', skill.reason)}", file=sys.stderr)
            sys.exit(1)
elif user_class == "rogue":
    if args.cast not in ("all", "both", "tools", "toolsOfTrade", "toolsofthetrade"):
        print("Skill requested not available in character class")
        sys.exit(1)
    # Tools of the Trade
    if args.cast in ("all", "both", "tools", "toolsOfTrade", "toolsofthetrade"):
        skill = requests.post(args.baseurl + "user/class/cast/toolsOfTrade", headers=headers, timeout=10)
        skill_response = skill.json()
        if not skill.ok or not skill_response.get('success', False):
            print(f"Habitica API error: {skill_response.get('error', skill.status_code)}: "
                  f"{skill_response.get('message', skill.reason)}", file=sys.stderr)
            sys.exit(1)
elif user_class == "healer":
    if args.cast not in ("all", "both", "protect", "protectAura", "protectiveaura", "blessing", "healAll"):
        print("Skill requested not available in character class")
        sys.exit(1)
    # Protective Aura
    if args.cast in ("all", "both", "protect", "protectAura", "protectiveaura"):
        skill = requests.post(args.baseurl + "user/class/cast/protectAura", headers=headers, timeout=10)
        skill_response = skill.json()
        if not skill.ok or not skill_response.get('success', False):
            print(f"Habitica API error: {skill_response.get('error', skill.status_code)}: "
                  f"{skill_response.get('message', skill.reason)}", file=sys.stderr)
            sys.exit(1)
    # Blessing
    if args.cast in ("all", "both", "blessing", "healAll"):
        skill = requests.post(args.baseurl + "user/class/cast/healAll", headers=headers, timeout=10)
        skill_response = skill.json()
        if not skill.ok or not skill_response.get('success', False):
            print(f"Habitica API error: {skill_response.get('error', skill.status_code)}: "
                  f"{skill_response.get('message', skill.reason)}", file=sys.stderr)
            sys.exit(1)
