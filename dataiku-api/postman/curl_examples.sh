#!/usr/bin/env bash
# Dataiku decision-tree project + optional mock API examples
# Edit the variables below, then copy/paste the individual curl commands.
# This file is documentation only; it is not meant to be executed top to bottom.

DSS_URL="http://localhost:10000"           # Design node URL
DSS_API_KEY="REPLACE_WITH_DSS_PUBLIC_API_KEY"
PROJECT_KEY="MYPROJECT"

TRAINING_SCENARIO_ID="train_decision_tree"
SCENARIO_ID="mock_scoring_scenario"

INPUT_DATASET="sample_customers"
TARGET_COLUMN="churn_flag"

API_URL="http://localhost:13000"           # API node URL, or embedded dev server URL/port
SERVICE_ID="decision-tree-api"             # API Designer service ID
API_KEY="REPLACE_WITH_SERVICE_API_KEY"     # API Designer service API key
PREDICTION_ENDPOINT_ID="score"             # Prediction endpoint ID
MOCK_ENDPOINT_ID="mock-message"            # Python function endpoint ID (optional)

# ===========================================================================
# 0. Train + evaluate a decision tree, deploy the saved model, register the API
#    (DSS public API, Bearer auth). Replace the body with your dataset/target.
# ===========================================================================
curl -X POST "$DSS_URL/public/api/projects/$PROJECT_KEY/scenarios/$TRAINING_SCENARIO_ID/run" \
  -H "Authorization: Bearer $DSS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "input_dataset": "'"$INPUT_DATASET"'",
    "target_column": "'"$TARGET_COLUMN"'",
    "max_depth": 5
  }'

# Read the training summary (metrics, features, saved model id, scoring path)
curl "$DSS_URL/public/api/projects/$PROJECT_KEY/variables/" \
  -H "Authorization: Bearer $DSS_API_KEY"

# List scenarios / saved models / API services to confirm IDs
curl "$DSS_URL/public/api/projects/$PROJECT_KEY/scenarios/" \
  -H "Authorization: Bearer $DSS_API_KEY"
curl "$DSS_URL/public/api/projects/$PROJECT_KEY/savedmodels/" \
  -H "Authorization: Bearer $DSS_API_KEY"
curl "$DSS_URL/public/api/projects/$PROJECT_KEY/apiservices/" \
  -H "Authorization: Bearer $DSS_API_KEY"

# ===========================================================================
# 3. Score with the real Prediction endpoint (Basic auth)
#    Username = service API key, password = empty  ->  curl -u "$API_KEY:"
#    Features below match examples/sample_customers.csv. Replace with your
#    model's actual features (see dt_model_summary.features or API Designer
#    Test queries).
# ===========================================================================
# Single record
curl -X POST "$API_URL/public/api/v1/$SERVICE_ID/$PREDICTION_ENDPOINT_ID/predict" \
  -u "$API_KEY:" \
  -H "Content-Type: application/json" \
  -d '{
    "features": {
      "tenure_months": 12,
      "monthly_charges": 70.5,
      "total_charges": 846.0,
      "contract_type": "month-to-month",
      "support_calls": 3
    }
  }'

# Multiple records
curl -X POST "$API_URL/public/api/v1/$SERVICE_ID/$PREDICTION_ENDPOINT_ID/predict-multi" \
  -u "$API_KEY:" \
  -H "Content-Type: application/json" \
  -d '{
    "items": [
      {"features": {"tenure_months": 12, "monthly_charges": 70.5, "total_charges": 846.0, "contract_type": "month-to-month", "support_calls": 3}},
      {"features": {"tenure_months": 60, "monthly_charges": 45.0, "total_charges": 2700.0, "contract_type": "two_year", "support_calls": 0}}
    ]
  }'

# Debug GET request
curl -X GET "$API_URL/public/api/v1/$SERVICE_ID/$PREDICTION_ENDPOINT_ID/predict-simple?tenure_months=12&monthly_charges=70.5&total_charges=846.0&contract_type=month-to-month&support_calls=3" \
  -u "$API_KEY:"

# ===========================================================================
# 1/2. Optional mock scenario + mock message endpoint (from the first kit)
# ===========================================================================
curl -X POST "$DSS_URL/public/api/projects/$PROJECT_KEY/scenarios/$SCENARIO_ID/run" \
  -H "Authorization: Bearer $DSS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello from curl!", "request_id": "curl-001"}'

curl -X POST "$API_URL/public/api/v1/$SERVICE_ID/$MOCK_ENDPOINT_ID/run" \
  -u "$API_KEY:" \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello from the mock endpoint!", "request_id": "curl-002", "trigger_scenario": true}'
