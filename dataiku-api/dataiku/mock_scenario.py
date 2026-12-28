# ---------------------------------------------------------------------------
# Dataiku mock scenario script (Python)
#
# Where to paste this:
#   Dataiku DSS -> Scenarios -> + New Scenario -> "Python script"
#   (or a step-based scenario with an "Execute Python code" step)
#   Scenario ID used in the Postman collection: mock_scoring_scenario
#
# How it is triggered by an API call:
#   POST {DSS_URL}/public/api/projects/{PROJECT_KEY}/scenarios/{SCENARIO_ID}/run
#   Header: Authorization: Bearer {DSS_API_KEY}
#   Body  : {"message": "hello", "request_id": "req-001"}
#
# What it does:
#   1. Reads trigger parameters sent in the API call body.
#   2. Builds a mock response payload.
#   3. Prints it to the scenario log ("Last runs" in the UI).
#   4. Stores it in the project variable "mock_scenario_last_message" so you
#      can read it back with:
#      GET {DSS_URL}/public/api/projects/{PROJECT_KEY}/variables/
#
# Note: a scenario is not an HTTP endpoint - the /run API call only returns a
# trigger acknowledgement (trigger fire). The message lives in the scenario
# log / project variable. To return a message directly in an HTTP response,
# use the companion Python function endpoint (mock_python_function_endpoint.py).
# ---------------------------------------------------------------------------

import json
from datetime import datetime, timezone

import dataiku
from dataiku.scenario import Scenario

scenario = Scenario()

# Parameters passed in the JSON body of the /run API call arrive here.
# They are also injected automatically when using "Run with custom parameters"
# from the scenario UI.
params = scenario.get_trigger_params() or {}

message = params.get("message") or "Mock scenario ran successfully!"
request_id = params.get("request_id") or "no-request-id"
extra = params.get("extra") or {}

payload = {
    "status": "ok",
    "message": message,
    "request_id": request_id,
    "extra": extra,
    "trigger": {
        "type": scenario.get_trigger_type(),
        "name": scenario.get_trigger_name(),
    },
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
}

# 1) Write the mock message to the scenario log.
print("=" * 60)
print("MOCK SCENARIO RESPONSE")
print(json.dumps(payload, indent=2, default=str))
print("=" * 60)

# 2) Persist the mock message so it can be read back over the DSS public API.
#    (Project variables accept strings, numbers, booleans, lists and dicts.)
client = dataiku.api_client()
project = client.get_project(dataiku.default_project_key())
variables = project.get_variables()
variables["standard"]["mock_scenario_last_message"] = payload
project.set_variables(variables)

print("Stored mock message in project variable 'mock_scenario_last_message'.")

# ---------------------------------------------------------------------------
# Next step for a REAL pipeline:
# Replace the mock payload above with your actual scenario logic, for example:
#   scenario.build_dataset("scoring_output_dataset")
# or call another scenario:
#   scenario.run_scenario("my_scoring_scenario")
# ---------------------------------------------------------------------------
