#!/usr/bin/env python3

import argparse
import os
import re
import sys
import requests


def unequip(gear):
    for _, v in gear.items():
        # If item ~ "base_0", you are already unequipped, so skip
        if "base_0" not in v:
            req = requests.post(args.baseurl + f'user/equip/equipped/{v}', headers=headers, timeout=10)
            req_response = req.json()
            if not req.ok or not req_response.get('success', False):
                print(f"Habitica API error: {req_response.get('error', req.status_code)}: "
                      f"{req_response.get('message', req.reason)}", file=sys.stderr)
                sys.exit(1)


# MAIN
parser = argparse.ArgumentParser(description="Template for equipping a special set of armor \
                                 to improve stats before casting party spells during a quest",
                                 epilog="See https://apidoc.habitica.com/#api-User-UserCast for the key map of class spells")
parser.add_argument('-c', '--cast',
                    required=True,
                    choices=['all', 'both', 'none', 'blessing', 'healAll', 'protect', 'protectAura', 'protectiveaura'],
                    help='Spell(s) to cast')
parser.add_argument('-b', '--bossquest',
                    action='store_true',
                    help='Equip a special equipment set for fighting bosses')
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

# Max out Constitution
aura = {
    "armor": "armor_healer_5",
    "head": "head_armoire_orangeCat",
    "shield": "shield_special_goldenknight",
    "weapon": "weapon_armoire_blueLongbow"
}
# Max out Constitution and Intelligence
blessing = {
    "armor": "armor_special_2",
    "head": "head_special_2",
    "shield": "shield_special_goldenknight",
    "weapon": "weapon_healer_6"
}
# Max out Strength
bossquest = {
    "armor": "armor_special_finnedOceanicArmor",
    "head": "head_special_2",
    "shield": "shield_armoire_perchingFalcon",
    "weapon": "weapon_special_2"
}
# Max out all attributes
quest = {
    "armor": "armor_special_2",
    "head": "head_special_2",
    "shield": "shield_special_goldenknight",
    "weapon": "weapon_special_2"
}

# If bossquest, then set questing equipment set to that
if args.bossquest:
    quest = bossquest

# First record what you're already wearing
req = requests.get(args.baseurl + "user", headers=headers, timeout=10)
api_response = req.json()
if not req.ok or not api_response.get('success', False):
    print(f"Habitica API error: {api_response.get('error', req.status_code)}: "
          f"{api_response.get('message', req.reason)}", file=sys.stderr)
    sys.exit(1)

# If you "equip" what you're already wearing, you unequip it
unequip(api_response.get('data', {}).get('items', {}).get('gear', {}).get('equipped', {}))

# Protective Aura
if args.cast in ("all", "both", "protect", "protectAura", "protectiveaura"):
    for _, v in aura.items():
        req = requests.post(args.baseurl + f'user/equip/equipped/{v}', headers=headers, timeout=10)
        req_response = req.json()
        if not req.ok or not req_response.get('success', False):
            print(f"Habitica API error: {req_response.get('error', req.status_code)}: "
                  f"{req_response.get('message', req.reason)}", file=sys.stderr)
            sys.exit(1)
    spell = requests.post(args.baseurl + "user/class/cast/protectAura", headers=headers, timeout=10)
    spell_response = spell.json()
    if not spell.ok or not spell_response.get('success', False):
        print(f"Habitica API error: {spell_response.get('error', spell.status_code)}: "
              f"{spell_response.get('message', spell.reason)}", file=sys.stderr)
        sys.exit(1)
    unequip(spell_response.get('data', {}).get('gear', {}).get('equipped', {}))

# Blessing
if args.cast in ("all", "both", "blessing", "healAll"):
    for _, v in blessing.items():
        req = requests.post(args.baseurl + f'user/equip/equipped/{v}', headers=headers, timeout=10)
        req_response = req.json()
        if not req.ok or not req_response.get('success', False):
            print(f"Habitica API error: {req_response.get('error', req.status_code)}: "
                  f"{req_response.get('message', req.reason)}", file=sys.stderr)
            sys.exit(1)
    spell = requests.post(args.baseurl + "user/class/cast/healAll", headers=headers, timeout=10)
    spell_response = spell.json()
    if not spell.ok or not spell_response.get('success', False):
        print(f"Habitica API error: {spell_response.get('error', spell.status_code)}: "
              f"{spell_response.get('message', spell.reason)}", file=sys.stderr)
        sys.exit(1)
    unequip(spell_response.get('data', {}).get('gear', {}).get('equipped', {}))

# Equip for quest
for _, v in quest.items():
    req = requests.post(args.baseurl + f'user/equip/equipped/{v}', headers=headers, timeout=10)
    req_response = req.json()
    if not req.ok or not req_response.get('success', False):
        print(f"Habitica API error: {req_response.get('error', req.status_code)}: "
              f"{req_response.get('message', req.reason)}", file=sys.stderr)
        sys.exit(1)
