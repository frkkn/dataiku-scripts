# ===========================================================================
# Dataiku decision-tree project - main scenario script
#
# WHERE TO PASTE THIS:
#   Scenarios -> + New Scenario -> "Python script" (custom Python scenario)
#   Scenario ID: train_decision_tree
#   Paste this whole file into the Script tab and Save.
#
# WHAT IT DOES (all in one run):
#   1. Reads input_dataset + target_column from trigger params, falling back
#      to project variables dt_input_dataset / dt_target_column.
#   2. Creates a Visual ML prediction task (Dataiku's native Decision Tree).
#   3. Trains it and reads the evaluation metrics.
#   4. Deploys (or re-deploys, when re-run) the Saved Model to the Flow.
#   5. Creates/updates the API Designer service + Prediction endpoint that
#      serves the Saved Model.
#   6. Stores a summary (metrics, features, saved model id, API path) in the
#      project variable dt_model_summary.
#
# HOW TO RUN IT:
#   UI : Scenario -> Run -> "Run with custom parameters", e.g.
#          {"input_dataset": "sample_customers", "target_column": "churn_flag"}
#   API: POST {DSS_URL}/public/api/projects/{PROJECT_KEY}/scenarios/train_decision_tree/run
#        Authorization: Bearer {DSS_API_KEY}
#        Content-Type: application/json
#        {"input_dataset": "sample_customers", "target_column": "churn_flag"}
#
# SUPPORTED TRIGGER PARAMS / PROJECT VARIABLES (params win over variables):
#   input_dataset     / dt_input_dataset      dataset name in the project (required)
#   target_column     / dt_target_column      column to predict (required)
#   model_name        / dt_model_name         Saved Model name (default decision_tree_model)
#   api_service_id    / dt_api_service_id     API Designer service id (default decision-tree-api)
#   api_endpoint_id   / dt_api_endpoint_id    Prediction endpoint id (default score)
#   prediction_type   / dt_prediction_type    auto | BINARY_CLASSIFICATION | MULTICLASS | REGRESSION
#   max_depth         / dt_max_depth          optional decision tree max_depth (int)
#   min_samples_leaf  / dt_min_samples_leaf   optional decision tree min_samples_leaf (int)
#   train_ratio       / dt_train_ratio        train/test split ratio (default 0.8)
#   metric            / dt_metric             optional metric name to report as primary
#
# After training: in API Designer, push/deploy the service to your API node or
# API Deployer (or use Actions -> Start Dev Server for local testing), then call:
#   POST {API_URL}/public/api/v1/{api_service_id}/{api_endpoint_id}/predict
#   Basic auth: username = service API key, password = empty
# ===========================================================================

import json
from datetime import datetime, timezone

import dataiku
from dataiku.scenario import Scenario

# Project variable names used as defaults when the trigger param is absent.
VAR_INPUT_DATASET = "dt_input_dataset"
VAR_TARGET_COLUMN = "dt_target_column"
VAR_MODEL_NAME = "dt_model_name"
VAR_API_SERVICE_ID = "dt_api_service_id"
VAR_API_ENDPOINT_ID = "dt_api_endpoint_id"
VAR_PREDICTION_TYPE = "dt_prediction_type"
VAR_MAX_DEPTH = "dt_max_depth"
VAR_MIN_SAMPLES_LEAF = "dt_min_samples_leaf"
VAR_TRAIN_RATIO = "dt_train_ratio"
VAR_METRIC = "dt_metric"
VAR_SUMMARY = "dt_model_summary"


def pick(params, variables, param_key, var_key, default=None):
    """Trigger param first, then project variable, then default."""
    value = params.get(param_key)
    if value is None or (isinstance(value, str) and value.strip() == ""):
        value = variables.get(var_key)
    if value is None or (isinstance(value, str) and value.strip() == ""):
        value = default
    return value


def optional_int(value):
    if value is None or (isinstance(value, str) and value.strip() in ("", "null", "None")):
        return None
    return int(value)


def json_safe(obj):
    return json.loads(json.dumps(obj, default=str))


def choose_primary_metric(metrics, prediction_type, requested_metric=None):
    if requested_metric:
        if requested_metric in metrics:
            return requested_metric, metrics[requested_metric]
        print("[decision-tree] WARNING: metric '{}' not found in metrics; choosing a default.".format(requested_metric))
    if prediction_type in ("BINARY_CLASSIFICATION", "MULTICLASS"):
        preferred = ["auc", "accuracy", "f1", "precision", "recall"]
    else:
        preferred = ["r2", "rmse", "mae", "mse"]
    for name in preferred:
        if name in metrics and isinstance(metrics[name], (int, float)):
            return name, metrics[name]
    for name, value in metrics.items():
        if isinstance(value, (int, float)):
            return name, value
    return None, None


def extract_feature_names(details):
    try:
        pre = details.get_preprocessing_settings() or {}
        per_feature = pre.get("per_feature") or pre.get("perFeature") or {}
        features = [
            name for name, item in per_feature.items()
            if isinstance(item, dict) and item.get("role") == "INPUT"
        ]
        return sorted(features)
    except Exception as exc:
        print("[decision-tree] Could not read feature list from model details: {}".format(exc))
        return []


def main():
    scenario = Scenario()
    params = scenario.get_trigger_params() or {}

    client = dataiku.api_client()
    project_key = dataiku.default_project_key()
    project = client.get_project(project_key)
    project_vars = project.get_variables()["standard"]

    # -----------------------------------------------------------------------
    # 1. Resolve dataset and target column
    # -----------------------------------------------------------------------
    input_dataset = pick(params, project_vars, "input_dataset", VAR_INPUT_DATASET)
    target_column = pick(params, project_vars, "target_column", VAR_TARGET_COLUMN)

    if not input_dataset or str(input_dataset).upper().startswith("YOUR_"):
        raise ValueError(
            "No input dataset given. Pass 'input_dataset' in the scenario trigger params "
            "or set the project variable '{}'.".format(VAR_INPUT_DATASET)
        )
    if not target_column or str(target_column).upper().startswith("YOUR_"):
        raise ValueError(
            "No target column given. Pass 'target_column' in the scenario trigger params "
            "or set the project variable '{}'.".format(VAR_TARGET_COLUMN)
        )
    input_dataset = str(input_dataset)
    target_column = str(target_column)

    model_name = str(pick(params, project_vars, "model_name", VAR_MODEL_NAME, "decision_tree_model"))
    api_service_id = str(pick(params, project_vars, "api_service_id", VAR_API_SERVICE_ID, "decision-tree-api"))
    api_endpoint_id = str(pick(params, project_vars, "api_endpoint_id", VAR_API_ENDPOINT_ID, "score"))

    raw_prediction_type = str(pick(params, project_vars, "prediction_type", VAR_PREDICTION_TYPE, "auto")).strip().upper()
    prediction_type_param = None
    if raw_prediction_type in ("AUTO", "NONE", "NULL", ""):
        prediction_type_param = None
    elif raw_prediction_type == "BINARY":
        prediction_type_param = "BINARY_CLASSIFICATION"
    elif raw_prediction_type in ("BINARY_CLASSIFICATION", "MULTICLASS", "REGRESSION"):
        prediction_type_param = raw_prediction_type
    else:
        raise ValueError(
            "Unsupported prediction_type '{}'. Use auto, BINARY_CLASSIFICATION, MULTICLASS or REGRESSION.".format(raw_prediction_type)
        )

    max_depth = optional_int(pick(params, project_vars, "max_depth", VAR_MAX_DEPTH))
    min_samples_leaf = optional_int(pick(params, project_vars, "min_samples_leaf", VAR_MIN_SAMPLES_LEAF))
    train_ratio = float(pick(params, project_vars, "train_ratio", VAR_TRAIN_RATIO, 0.8))
    requested_metric = pick(params, project_vars, "metric", VAR_METRIC)

    if max_depth is not None and max_depth < 1:
        raise ValueError("max_depth must be >= 1")
    if min_samples_leaf is not None and min_samples_leaf < 1:
        raise ValueError("min_samples_leaf must be >= 1")
    if not (0 < train_ratio < 1):
        raise ValueError("train_ratio must be between 0 and 1 (exclusive)")

    dataset_names = {d.name for d in project.list_datasets(include_shared=True)}
    if input_dataset not in dataset_names:
        raise ValueError(
            "Dataset '{}' was not found in project '{}'. Available datasets: {}".format(
                input_dataset, project_key, sorted(dataset_names)
            )
        )

    schema = project.get_dataset(input_dataset).get_schema()
    columns = [c.get("name") for c in schema.get("columns", [])]
    if columns and target_column not in columns:
        raise ValueError(
            "Target column '{}' not found in dataset '{}'. Columns: {}".format(
                target_column, input_dataset, columns
            )
        )

    print("[decision-tree] Project: {}".format(project_key))
    print("[decision-tree] Input dataset: {}".format(input_dataset))
    print("[decision-tree] Target column: {}".format(target_column))
    print("[decision-tree] Saved model name: {}".format(model_name))
    print("[decision-tree] API service/endpoint: {} / {}".format(api_service_id, api_endpoint_id))

    # -----------------------------------------------------------------------
    # 2. Create the Visual ML prediction task
    # -----------------------------------------------------------------------
    print("[decision-tree] Creating Visual ML prediction task...")
    mltask = project.create_prediction_ml_task(
        input_dataset=input_dataset,
        target_variable=target_column,
        ml_backend_type="PY_MEMORY",
        guess_policy="DECISION_TREE",
        prediction_type=prediction_type_param,
        wait_guess_complete=True,
    )

    settings = mltask.get_settings()
    prediction_type = settings.get_prediction_type()
    if prediction_type in ("BINARY_CLASSIFICATION", "MULTICLASS"):
        algorithm_name = "DECISION_TREE_CLASSIFICATION"
    elif prediction_type == "REGRESSION":
        algorithm_name = "DECISION_TREE_REGRESSION"
    else:
        raise ValueError("Unexpected prediction type '{}'".format(prediction_type))

    # Keep ONLY the decision tree algorithm enabled.
    if hasattr(settings, "disable_all_algorithms"):
        settings.disable_all_algorithms()
    else:
        for name in settings.get_all_possible_algorithm_names():
            try:
                settings.set_algorithm_enabled(name, False)
            except Exception:
                pass
    settings.set_algorithm_enabled(algorithm_name, True)

    algo_settings = settings.get_algorithm_settings(algorithm_name)
    if max_depth is not None:
        # Lists are explicit hyperparameter values (here: a single fixed value).
        algo_settings.max_depth = [max_depth]
    if min_samples_leaf is not None:
        algo_settings.min_samples_leaf = [min_samples_leaf]

    settings.get_split_params().set_split_random(train_ratio=train_ratio)
    settings.save()

    print("[decision-tree] Prediction type: {}".format(prediction_type))
    print("[decision-tree] Algorithm: {}".format(algorithm_name))
    print("[decision-tree] Hyperparameters: max_depth={}, min_samples_leaf={}, train_ratio={}".format(
        max_depth, min_samples_leaf, train_ratio
    ))

    # -----------------------------------------------------------------------
    # 3. Train and evaluate
    # -----------------------------------------------------------------------
    print("[decision-tree] Training decision tree (this may take a little while)...")
    trained_model_ids = mltask.train(
        session_name="scenario_train",
        session_description="Decision tree trained by scenario train_decision_tree",
    )
    if not trained_model_ids:
        raise RuntimeError("ML task training finished but returned no trained model id.")
    trained_model_id = trained_model_ids[0]

    details = mltask.get_trained_model_details(trained_model_id)
    raw_metrics = json_safe(details.get_performance_metrics())
    scalar_metrics = {
        k: v for k, v in raw_metrics.items()
        if isinstance(v, (int, float, bool, str)) or v is None
    }
    primary_metric_name, primary_metric_value = choose_primary_metric(
        scalar_metrics, prediction_type, requested_metric
    )
    features = extract_feature_names(details)

    print("[decision-tree] Trained model id: {}".format(trained_model_id))
    print("[decision-tree] Evaluation metrics (test set):")
    print(json.dumps(scalar_metrics, indent=2, default=str))
    if primary_metric_name is not None:
        print("[decision-tree] Primary metric: {} = {}".format(primary_metric_name, primary_metric_value))
    print("[decision-tree] Model features: {}".format(features))

    # -----------------------------------------------------------------------
    # 4. Deploy (or re-deploy) the Saved Model to the Flow
    # -----------------------------------------------------------------------
    existing_saved_model_id = None
    for saved_model in project.list_saved_models():
        if saved_model.get("name") == model_name:
            existing_saved_model_id = saved_model.get("id")
            break

    if existing_saved_model_id:
        print("[decision-tree] Updating existing Saved Model '{}' ({})...".format(model_name, existing_saved_model_id))
        mltask.redeploy_to_flow(
            model_id=trained_model_id,
            saved_model_id=existing_saved_model_id,
            activate=True,
        )
        saved_model_id = existing_saved_model_id
        deploy_action = "redeployed_existing_saved_model"
    else:
        print("[decision-tree] Deploying new Saved Model '{}' to the Flow...".format(model_name))
        ret = mltask.deploy_to_flow(trained_model_id, model_name, input_dataset)
        saved_model_id = ret["savedModelId"]
        deploy_action = "created_new_saved_model"

    print("[decision-tree] Saved Model id: {}".format(saved_model_id))

    # -----------------------------------------------------------------------
    # 5. Create/update the API Designer service and Prediction endpoint
    # -----------------------------------------------------------------------
    existing_services = {s.id for s in project.list_api_services(as_type="listitems")}
    service_created = api_service_id not in existing_services
    if service_created:
        print("[decision-tree] Creating API service '{}'...".format(api_service_id))
        project.create_api_service(api_service_id)

    service = project.get_api_service(api_service_id)
    service_settings = service.get_settings()
    endpoints = service_settings.endpoints
    existing_endpoint = next((e for e in endpoints if e.get("id") == api_endpoint_id), None)

    if existing_endpoint is None:
        print("[decision-tree] Adding Prediction endpoint '{}' to service '{}'...".format(api_endpoint_id, api_service_id))
        service_settings.add_prediction_endpoint(api_endpoint_id, saved_model_id)
        endpoint_action = "created_prediction_endpoint"
    else:
        if existing_endpoint.get("type") not in (None, "STD_PREDICTION"):
            raise ValueError(
                "Endpoint '{}' already exists in service '{}' with type '{}' (expected STD_PREDICTION).".format(
                    api_endpoint_id, api_service_id, existing_endpoint.get("type")
                )
            )
        existing_endpoint["modelRef"] = saved_model_id
        endpoint_action = "updated_existing_prediction_endpoint"

    service_settings.save()

    scoring_path = "/public/api/v1/{}/{}/predict".format(api_service_id, api_endpoint_id)
    print("[decision-tree] API Designer service/endpoint ready. Scoring URL path: {}".format(scoring_path))

    # -----------------------------------------------------------------------
    # 6. Persist a summary in a project variable (readable from UI or API)
    # -----------------------------------------------------------------------
    summary = {
        "status": "SUCCESS",
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "project_key": project_key,
        "input_dataset": input_dataset,
        "target_column": target_column,
        "prediction_type": prediction_type,
        "algorithm": algorithm_name,
        "hyperparameters": {
            "max_depth": max_depth,
            "min_samples_leaf": min_samples_leaf,
            "train_ratio": train_ratio,
        },
        "features": features,
        "metrics": scalar_metrics,
        "primary_metric": {"name": primary_metric_name, "value": primary_metric_value},
        "saved_model": {
            "id": saved_model_id,
            "name": model_name,
            "action": deploy_action,
        },
        "api": {
            "service_id": api_service_id,
            "endpoint_id": api_endpoint_id,
            "service_created": service_created,
            "endpoint_action": endpoint_action,
            "scoring_path": scoring_path,
        },
        "ml_task": {
            "analysis_id": mltask.analysis_id,
            "ml_task_id": mltask.mltask_id,
            "trained_model_id": trained_model_id,
        },
    }

    all_vars = project.get_variables()
    all_vars["standard"][VAR_SUMMARY] = summary
    project.set_variables(all_vars)

    print("=" * 70)
    print("DECISION TREE TRAINING SUMMARY")
    print(json.dumps(summary, indent=2, default=str))
    print("=" * 70)
    print("[decision-tree] Stored summary in project variable '{}'.".format(VAR_SUMMARY))
    print("[decision-tree] Next: API Designer -> service '{}' -> Push/Deploy, or start Dev Server, then score via {}".format(
        api_service_id, scoring_path
    ))


main()
