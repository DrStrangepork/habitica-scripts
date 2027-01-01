# habitica-scripts [![Build Status](https://travis-ci.org/DrStrangepork/habitica-scripts.svg?branch=master)](https://travis-ci.org/DrStrangepork/habitica-scripts)

Miscellaneous scripts for [Habitica](http://habitica.com)

## Contents

- 30-day.py
  - A 30-day escalating ab/squat exercise routine that creates:
    - One daily "30-Day Ab/Squat Challenge" to track your trend
    - One todo for each day of the Challenge
- am-i-on-a-quest.py
  - Are you participating in a quest or pending quest? Returns "Yes" or "No"
    - Can also return error codes 0 or 1 rather than "Yes" or "No"
- am-i-sleeping.py
  - Are you sleeping at the Inn? Returns "Yes" or "No"
    - Can also return error codes 0 or 1 rather than "Yes" or "No"
- autoforward-missed-dailys.py
  - Based on a specific tag, if a daily is missed, it will be added to the current day's dailys
  - For use with non-daily dailys, e.g. dailys that repeat every Monday
- cast-party-skills.py
  - Cast party skills (supersedes former cast-party-spells.py script)
- cast-party-spells-with-equip.py (formerly cast-party-spells.py)
  - Template for equipping a special set of armor to improve stats before casting party spells during a quest. The script is set to the ideal settings for my current avatar (lvl 69 Healer) - first, equip gear for peak CON then cast Protective Aura; second, equip gear for peak CON/INT then cast Blessing; finally, equip gear for peak STR to quest - but you can change it to what best suits your situation.
- feed-pets.py
  - Feed hungry pets with all available food items
- get-group-data.py
  - Dumps group data to a file `group-data.json` in the current directory (default group: party)
- get-last-loggedin-timestamp.py
  - Displays your last loggedin timestamp (when you first logged in after your Custom Day Start time)
- get-tasks.py
  - Dumps your tasks to a file `user-tasks.json` in the current directory
- get-user-data.py
  - Dumps your user data to a file `user-data.json` in the current directory
- go-to-sleep.py
  - Go to sleep at the Inn
- habitica-backup.py
  - Backs up the JSON data export for offline storage
- party-health-check.py
  - Checks the health of all party members and casts Blessing until all members are above a given threshold (default 30hp)
- push-todos-with-duedates-to-top.py
  - Moves active tasks with duedates to the top of the To-Dos list in order of duedate, then task value (the more red, the higher the order in the list)
- refill-health.py
  - Increases health points if less than given threshold
- refill-mana.py
  - Increases mana points if less than given threshold
- set-global-attribute-training.py
  - Sets the training attribute on your tasks to a given attribute (str, int, con, per)
- task-delete.sh
  - Simple bash script that deletes a given task ID

## Installation

- Install [Python 3](https://www.python.org/downloads/) and (possibly) [pip](https://pip.pypa.io/en/stable/installing/#do-i-need-to-install-pip)
- Clone the repo
  - `git clone https://github.com/DrStrangepork/habitica-scripts.git`
- Create and activate a Python virtual environment, then install the required packages:

```bash
python3 -m venv ~/.venvs/personal
source ~/.venvs/personal/bin/activate
python -m pip install --upgrade pip setuptools
python -m pip install -r requirements-dev.txt
```

Run the local test suite with:

```bash
python -m pytest
```

The test suite uses local mock API responses by default. To enable the read-only live
Habitica test with a development account, copy the provided template:

```bash
cp .env.example .env
```

Then set `HAB_API_USER` and `HAB_API_TOKEN` in `.env`. Leave
`RUN_LIVE_API_TESTS=true` to enable the live test:

```dotenv
HAB_API_USER=your-development-user-id
HAB_API_TOKEN=your-development-api-token
RUN_LIVE_API_TESTS=true
```

`.env` is ignored by Git and overrides production credentials inherited from the
shell for this test run. Do not commit test credentials. Set
`RUN_LIVE_API_TESTS=false` to run only the mock tests.

## Customize

These scripts access your Habitica account via the [Habitica API](https://apidoc.habitica.com/), so you must get your User ID and API Token from the [API Settings](https://habitica.com/#/options/settings/api) page of your account. You can either set the environment variables `HAB_API_USER` and `HAB_API_TOKEN` to your User ID and API Token or set them via the `-u` and `-k` arguments, respectively, on the command line (only for `*.py` scripts).

## shell/curl example

- To delete all unfinished todo's within a 30-day challenge:

```bash
for id in $(curl -H "x-api-key: $HAB_API_TOKEN" -H "x-api-user: $HAB_API_USER" -H "x-client: $HAB_API_USER-habitica-scripts" -H "Content-Type:application/json" https://habitica.com/api/v3/tasks/user | \
    jq -r '.[] | select(.type == "todo") | select(.text | startswith("30-Day Ab/Squat Challenge")) | select(.completed == false) | .id' | \
    sed 's/\\r//g'); do
  ./task-delete.sh "$id"
done
```

- The above requires [jq](https://stedolan.github.io/jq/) and the environment variable settings mentioned above

<!---
### To-do
1. Create authentication scheme similar to AWS CLI (for saving API keys)
2. Add task up/down scripts
3. Add '--baseurl' argument to all
--->
