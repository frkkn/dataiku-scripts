# ===========================================================================
# Optional helper snippet - create/update API Designer service + Prediction endpoint
#
# WHERE TO PUT THIS:
#   Project -> Code -> Notebooks -> New Python notebook -> paste & run,
#   OR as a one-off "Execute Python code" scenario step.
#   (You do NOT need this if you used 01_train_decision_tree_scenario.py,
#    because that scenario already creates the service and endpoint.)
#
# Use it when you already have a Saved Model in the Flow and want to attach
# (or re-point) a Prediction endpoint to it.
# ===========================================================================

import dataiku

# --- EDIT THESE -------------------------------------------------------------
PROJECT_KEY = dataiku.default_project_key()
SAVED_MODEL_NAME = "decision_tree_model"   # or set SAVED_MODEL_ID below
SAVED_MODEL_ID = None                      # e.g. "S-abc123"; None = look up by name
API_SERVICE_ID = "decision-tree-api"
API_ENDPOINT_ID = "score"
# ---------------------------------------------------------------------------

client = dataiku.api_client()
project = client.get_project(PROJECT_KEY)

if SAVED_MODEL_ID is None:
    matches = [m for m in project.list_saved_models() if m.get("name") == SAVED_MODEL_NAME]
    if not matches:
        raise ValueError(
            "No Saved Model named '{}'. Saved models: {}".format(
                SAVED_MODEL_NAME, [m.get("name") for m in project.list_saved_models()]
            )
        )
    SAVED_MODEL_ID = matches[0]["id"]

existing_services = {s.id for s in project.list_api_services(as_type="listitems")}
if API_SERVICE_ID not in existing_services:
    print("Creating API service '{}'...".format(API_SERVICE_ID))
    project.create_api_service(API_SERVICE_ID)

service = project.get_api_service(API_SERVICE_ID)
settings = service.get_settings()
endpoint = next((e for e in settings.endpoints if e.get("id") == API_ENDPOINT_ID), None)

if endpoint is None:
    print("Adding Prediction endpoint '{}' -> saved model {}".format(API_ENDPOINT_ID, SAVED_MODEL_ID))
    settings.add_prediction_endpoint(API_ENDPOINT_ID, SAVED_MODEL_ID)
else:
    if endpoint.get("type") not in (None, "STD_PREDICTION"):
        raise ValueError("Endpoint '{}' exists with type '{}'".format(API_ENDPOINT_ID, endpoint.get("type")))
    print("Updating endpoint '{}' modelRef -> saved model {}".format(API_ENDPOINT_ID, SAVED_MODEL_ID))
    endpoint["modelRef"] = SAVED_MODEL_ID

settings.save()
print("Done. Scoring path: /public/api/v1/{}/{}/predict".format(API_SERVICE_ID, API_ENDPOINT_ID))
print("Next: API Designer -> {} -> Security/Authorization (set API key or Public) -> Push/Deploy or Dev Server.".format(API_SERVICE_ID))
