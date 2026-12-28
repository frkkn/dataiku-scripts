# ---------------------------------------------------------------------------
# Dataiku API Designer - Python function endpoint (mock message)
#
# Where to paste this:
#   Project -> API Designer -> your API service -> New endpoint
#   -> Custom function -> Python ("Python function")
#   Endpoint ID used in the Postman collection: mock-message
#   Settings tab -> function name: api_py_function
#
# URL after deployment (API node or embedded dev server):
#   POST {API_URL}/public/api/v1/{SERVICE_ID}/mock-message/run
#   Auth: Basic, username = {SERVICE_API_KEY}, password = empty
#   Body: {"message": "Hello from Postman!", "request_id": "req-001",
#          "trigger_scenario": true}
#
# What it does:
#   1. Returns a JSON mock message in the HTTP response body (in the
#      "response" field added by Dataiku).
#   2. Optionally triggers the Dataiku mock scenario via the DSS public API,
#      so one API call both runs the scenario and returns a message.
#
# Before using: edit the four configuration values below.
# For production, do not hardcode secrets in the endpoint code - read them
# from environment variables or a secret manager instead.
# ---------------------------------------------------------------------------

from datetime import datetime, timezone


# --- EDIT THESE VALUES ------------------------------------------------------
DSS_URL = "http://localhost:10000"          # URL reachable from the API node
DSS_API_KEY = "REPLACE_WITH_DSS_API_KEY"   # DSS public API key with RUN_JOBS on the project
PROJECT_KEY = "MYPROJECT"                   # Dataiku project key
SCENARIO_ID = "mock_scoring_scenario"       # Scenario ID to trigger
TRIGGER_SCENARIO = True                     # Set False to only return the mock message
# ---------------------------------------------------------------------------


def _trigger_mock_scenario(message, request_id):
    """Trigger the mock scenario through the DSS public REST API."""
    import requests

    url = "{}/public/api/projects/{}/scenarios/{}/run".format(
        DSS_URL.rstrip("/"), PROJECT_KEY, SCENARIO_ID
    )
    headers = {
        "Authorization": "Bearer {}".format(DSS_API_KEY),
        "Content-Type": "application/json",
    }
    body = {"message": message, "request_id": request_id}

    resp = requests.post(url, headers=headers, json=body, timeout=15)
    resp.raise_for_status()
    return resp.json() if resp.text else {}


def _as_bool(value, default=True):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def api_py_function(message="Hello from the Dataiku mock API!",
                     request_id=None,
                     trigger_scenario=TRIGGER_SCENARIO):
    """
    Entry point called by the API endpoint.

    The JSON keys sent in the POST body must match these parameter names.
    The returned value must be JSON-serializable; Dataiku wraps it in
    {"response": <return value>, "timing": {...}, "apiContext": {...}}.
    """
    should_trigger = _as_bool(trigger_scenario, default=TRIGGER_SCENARIO)
    scenario_result = None
    scenario_error = None

    if should_trigger:
        try:
            scenario_result = _trigger_mock_scenario(message, request_id)
        except Exception as exc:  # keep returning the mock message even if triggering fails
            scenario_error = "{}: {}".format(type(exc).__name__, exc)

    return {
        "status": "ok" if scenario_error is None else "partial",
        "message": message,
        "request_id": request_id,
        "scenario_triggered": bool(should_trigger and scenario_error is None),
        "scenario_run": scenario_result,
        "scenario_error": scenario_error,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
