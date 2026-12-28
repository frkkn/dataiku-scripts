# ===========================================================================
# Optional snippet - read back the trained model summary / evaluation metrics
#
# WHERE TO PUT THIS:
#   Project -> Code -> Notebooks -> New Python notebook -> paste & run,
#   OR in a custom Python scenario step.
# ===========================================================================

import json
import dataiku

client = dataiku.api_client()
project = client.get_project(dataiku.default_project_key())

# 1) Summary written by the train_decision_tree scenario
variables = project.get_variables()["standard"]
summary = variables.get("dt_model_summary")
print("Stored summary (dt_model_summary):")
print(json.dumps(summary, indent=2, default=str))

# 2) Live metrics from the Saved Model itself (active version, if one exists)
if summary and summary.get("saved_model", {}).get("id"):
    model = project.get_saved_model(summary["saved_model"]["id"])
    versions = model.list_versions()
    print("\nSaved model versions:", [v.get("id") for v in versions])
    if versions:
        active = model.get_active_version()
        print("Active version:", active.get("id"))
        details = model.get_version_details(active["id"])
        print("Saved model performance metrics:")
        print(json.dumps(details.get_performance_metrics(), indent=2, default=str))
