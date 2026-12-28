#!/usr/bin/env bash
# Dataiku model scoring + mock API examples
# Edit the variables below, then copy/paste the individual curl commands.
# This file is documentation only; it is not meant to be executed top to bottom.

DSS_URL="http://localhost:10000"           # Design node URL
DSS_API_KEY="REPLACE_WITH_DSS_PUBLIC_API_KEY"
PROJECT_KEY="MYPROJECT"
SCENARIO_ID="mock_scoring_scenario"

API_URL="http://localhost:13000"           # API node URL, or embedded dev server URL/port
SERVICE_ID="mock-scoring"                  # API Designer service ID
API_KEY="REPLACE_WITH_SERVICE_API_KEY"     # API Designer service API key
MOCK_ENDPOINT_ID="mock-message"            # Python function endpoint ID
PREDICTION_ENDPOINT_ID="score"             # Prediction endpoint ID

# ---------------------------------------------------------------------------
# 1. Trigger the mock scenario through the DSS public API (Bearer auth)
#    The response is a trigger fire acknowledgement, not the scenario output.
# ---------------------------------------------------------------------------
curl -X POST "$DSS_URL/public/api/projects/$PROJECT_KEY/scenarios/$SCENARIO_ID/run" \
  -H "Authorization: Bearer $DSS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello from curl!", "request_id": "curl-001"}'

# Read the last mock message written by the scenario to the project variable
curl "$DSS_URL/public/api/projects/$PROJECT_KEY/variables/" \
  -H "Authorization: Bearer $DSS_API_KEY"

# List scenarios to confirm the scenario ID
curl "$DSS_URL/public/api/projects/$PROJECT_KEY/scenarios/" \
  -H "Authorization: Bearer $DSS_API_KEY"

# ---------------------------------------------------------------------------
# 2. Call the API Designer Python function endpoint (Basic auth)
#    Username = service API key, password = empty  ->  curl -u "$API_KEY:"
#    Returns the mock message directly and triggers the scenario.
# ---------------------------------------------------------------------------
curl -X POST "$API_URL/public/api/v1/$SERVICE_ID/$MOCK_ENDPOINT_ID/run" \
  -u "$API_KEY:" \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello from the mock endpoint!", "request_id": "curl-002", "trigger_scenario": true}'

# ---------------------------------------------------------------------------
# 3. Score with the real Prediction endpoint (Basic auth)
#    Replace feature_1 / feature_2 / feature_3 with the feature columns of
#    your model (easiest: copy a test query from API Designer -> Test queries).
# ---------------------------------------------------------------------------
# Single record
curl -X POST "$API_URL/public/api/v1/$SERVICE_ID/$PREDICTION_ENDPOINT_ID/predict" \
  -u "$API_KEY:" \
  -H "Content-Type: application/json" \
  -d '{
    "features": {
      "feature_1": 0.0,
      "feature_2": 0.0,
      "feature_3": "value"
    }
  }'

# Multiple records
curl -X POST "$API_URL/public/api/v1/$SERVICE_ID/$PREDICTION_ENDPOINT_ID/predict-multi" \
  -u "$API_KEY:" \
  -H "Content-Type: application/json" \
  -d '{
    "items": [
      {"features": {"feature_1": 0.0, "feature_2": 0.0, "feature_3": "value"}},
      {"features": {"feature_1": 1.0, "feature_2": 0.5, "feature_3": "other"}}
    ]
  }'

# Debug GET request
curl -X GET "$API_URL/public/api/v1/$SERVICE_ID/$PREDICTION_ENDPOINT_ID/predict-simple?feature_1=0.0&feature_2=0.0&feature_3=value" \
  -u "$API_KEY:"
