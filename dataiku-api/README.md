# Dataiku Decision Tree Project — Train, Evaluate, Serve via API

Give Dataiku an **input dataset** and a **target column** (e.g. a 0/1 flag) and this kit will:

1. Train a **Decision Tree** with Dataiku's native Visual ML engine.
2. **Evaluate** it and record the metrics.
3. Deploy/redeploy the **Saved Model** to the Flow.
4. Create/update an **API Designer Prediction endpoint** for the model.
5. Let you **score records from Postman** (or curl / any HTTP client).

It also keeps the optional **mock scenario + mock message endpoint** from the first version of the kit.

---

## 1. How the project works

```
 input dataset + target column
        │  (scenario trigger params, or project variables dt_*)
        ▼
 Scenario "train_decision_tree"  (Python scenario)
   1. create Visual ML prediction task
   2. keep only Decision Tree enabled (optionally set max_depth / min_samples_leaf)
   3. train + read test-set metrics
   4. deploy / redeploy Saved Model "decision_tree_model" to the Flow
   5. create / update API service "decision-tree-api" + Prediction endpoint "score"
   6. write summary to project variable "dt_model_summary"
        │
        ▼
 API Designer service (push/deploy to API node or API Deployer, or Dev Server)
        │
        ▼
 POST {API_URL}/public/api/v1/decision-tree-api/score/predict
        │
        ▼
 {"result": {"prediction": ..., "probas": {...}}}
```

Two different APIs are involved — remember which auth each uses:

| Call | Base URL | Auth |
|---|---|---|
| **DSS public API** (run training scenario, read project variables) | `…/public/api/projects/<project_key>/scenarios/...` | **Bearer**: DSS API key (`dss_api_key`), needs `RUN_JOBS` on the project |
| **API Designer endpoint** (score with the model) | `…/public/api/v1/<service_id>/<endpoint_id>/predict` | **Basic**: username = *service API key*, password = empty (or Public) |

---

## 2. Where each snippet goes

| # | File | Where to put it in Dataiku | Purpose |
|---|---|---|---|
| 1 | `examples/sample_customers.csv` | **Datasets → New Dataset → Upload** (optional, only to test) → name it `sample_customers` | Sample data with target flag `churn_flag` |
| 2 | `dataiku/project_variables.json` | **More Options (…) → Variables → Global variables** (optional defaults) | `dt_input_dataset`, `dt_target_column`, model name, service/endpoint IDs, tree hyperparameters |
| 3 | `dataiku/01_train_decision_tree_scenario.py` | **Scenarios → + New Scenario → Python script**, scenario ID `train_decision_tree` → paste into Script tab → Save | Main training + evaluation + deployment + API registration scenario |
| 4 | `dataiku/02_create_api_service_endpoint.py` | Optional: **Code → Notebooks** or a one-off scenario step | Manually create/update the API service + Prediction endpoint for an existing Saved Model (the main scenario already does this) |
| 5 | `dataiku/03_read_model_summary.py` | Optional: **Code → Notebooks** | Print `dt_model_summary` and live metrics from the Saved Model |
| 6 | API Designer service/endpoint | Created automatically by snippet 3 (or UI: **API Designer → New service → Prediction endpoint**) | Serves the model at `/predict` |
| 7 | `dataiku/mock_scenario.py` | Optional: **Scenarios → + New Scenario → Python script**, ID `mock_scoring_scenario` | Mock scenario from the first kit |
| 8 | `dataiku/mock_python_function_endpoint.py` | Optional: **API Designer → service → New endpoint → Custom function → Python**, ID `mock-message` | Mock message endpoint from the first kit (can live in the same `decision-tree-api` service) |
| 9 | `postman/Dataiku_Mock_Scoring.postman_collection.json` + environment file | **Postman → Import** | Training trigger, metrics read, scoring, and mock calls |

`examples/score_payload.json` is a ready-made `/predict` body for the sample dataset.

**Environment:** the scenario uses only Dataiku built-in APIs (`dataiku` / `dataikuapi`); no third-party packages are needed. No custom endpoint code is needed for the model — Dataiku builds the scoring API from the Saved Model. API Designer / API node / API Deployer features depend on your DSS license/edition.

---

## 3. Step-by-step project setup

### Step 1 — Create the project and add your dataset

1. In DSS create a project (or open an existing one). Note its **project key** (`project_key` in Postman).
2. **Datasets → New Dataset → Upload** your CSV (or `examples/sample_customers.csv`) and name it, e.g. `sample_customers`.
3. Make sure the dataset is built / has a schema and contains the target column (e.g. `churn_flag`).

### Step 2 — Set project variables (optional defaults)

Go to **More Options (…) → Variables → Global variables** and paste `dataiku/project_variables.json`, editing the first two lines:

```json
{
  "dt_input_dataset": "YOUR_INPUT_DATASET",
  "dt_target_column": "YOUR_TARGET_COLUMN",
  "dt_model_name": "decision_tree_model",
  "dt_api_service_id": "decision-tree-api",
  "dt_api_endpoint_id": "score",
  "dt_prediction_type": "auto",
  "dt_max_depth": "",
  "dt_min_samples_leaf": "",
  "dt_train_ratio": 0.8,
  "dt_metric": ""
}
```

You can either edit these variables (e.g. `dt_input_dataset = sample_customers`, `dt_target_column = churn_flag`) **or** leave them and pass `input_dataset` / `target_column` every time you run the scenario. Scenario trigger params override project variables.

Other useful variables:
- `dt_prediction_type`: `auto` (Dataiku guesses binary/multiclass/regression), or `BINARY_CLASSIFICATION`, `MULTICLASS`, `REGRESSION`.
- `dt_max_depth`, `dt_min_samples_leaf`: optional tree hyperparameters (numbers, or blank for Dataiku defaults).
- `dt_train_ratio`: train/test split ratio (default `0.8`).
- `dt_metric`: optional metric name to report as primary (e.g. `auc`, `f1`, `accuracy`, `r2`, `rmse`).

### Step 3 — Create the training scenario

1. **Scenarios** (top navigation) → **+ New Scenario** → **Python script** (custom Python scenario).
2. Scenario ID: `train_decision_tree`.
3. Paste the entire content of `dataiku/01_train_decision_tree_scenario.py` into the **Script** tab.
4. Save.

### Step 4 — Run it with your dataset and target flag

**Option A — DSS UI:** open the scenario → **Run → Run with custom parameters** → paste:

```json
{
  "input_dataset": "sample_customers",
  "target_column": "churn_flag",
  "max_depth": 5
}
```

For your own data use your dataset name and target column (e.g. `"target_column": "is_churn"`). All params except the dataset/target are optional.

**Option B — API / Postman:** request **0.1** in the collection (or the curl below):

```bash
curl -X POST "http://localhost:10000/public/api/projects/MYPROJECT/scenarios/train_decision_tree/run" \
  -H "Authorization: Bearer DSS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"input_dataset": "sample_customers", "target_column": "churn_flag", "max_depth": 5}'
```

This returns only a trigger acknowledgement (the run is asynchronous). Use requests **0.2** and **0.3**, or DSS → Scenarios → Last runs, to follow the run and read the log.

**What the run creates / updates:**

- A new Visual ML analysis with a Decision Tree (viewable in the project's Lab / Models).
- A **Saved Model** named `decision_tree_model` in the Flow (first run: created; later runs: new active version via `redeploy_to_flow`).
- An **API Designer service** `decision-tree-api` with a **Prediction endpoint** `score` bound to that Saved Model.
- Project variable **`dt_model_summary`** containing:
  - `input_dataset`, `target_column`, `prediction_type`, `algorithm`
  - `hyperparameters` (`max_depth`, `min_samples_leaf`, `train_ratio`)
  - `features` (exact feature names the API expects)
  - `metrics` (test-set metrics: e.g. `auc`, `accuracy`, `f1`, `precision`, `recall`, `logLoss` for classification; `r2`, `rmse`, `mae` for regression)
  - `primary_metric`
  - `saved_model` (`id`, `name`)
  - `api` (`service_id`, `endpoint_id`, `scoring_path`)
  - `ml_task` (`analysis_id`, `ml_task_id`, `trained_model_id`)

**Where to inspect evaluation:** open the Saved Model in the Flow → **Performance** tab, or the Lab analysis, or read `dt_model_summary` (Postman request **0.4**, or run `dataiku/03_read_model_summary.py` in a notebook). The scenario log also prints all scalar metrics and the full `DECISION TREE TRAINING SUMMARY` block.

### Step 5 — Configure API security

In **API Designer → `decision-tree-api` → Security / Authorization** (UI labels vary slightly by DSS version):

- **Public** — no auth, convenient for local tests only.
- **API keys** — create a service API key and use it in Postman as Basic username with empty password. Restart/update the deployment after changing auth.

This **service API key** is different from the **DSS API key** used for the scenario calls.

### Step 6 — Deploy / make the endpoint callable

The scenario registers the service and endpoint in API Designer; to expose it over HTTP:

- **Production:** API Designer → **Push to API Deployer** (or create a package for an API node) → deploy to your infrastructure → start the deployment. Copy the URL into `api_url`.
- **Quick local test (no API node):** API Designer → **Actions → Start Dev Server**, note the port (usually no auth on Dev Server; use `http://localhost:<port>` as `api_url`, and switch Postman auth to **No Auth** if needed).

Scoring URL:

```
POST {API_URL}/public/api/v1/decision-tree-api/score/predict
```

**After each retrain**, push/deploy a new version of the service (or restart the Dev Server) so the API node picks up the new active model version.

### Step 7 — Score with Postman / curl

Sample request using the sample dataset features (`examples/score_payload.json`):

```bash
curl -X POST "http://localhost:13000/public/api/v1/decision-tree-api/score/predict" \
  -u "SERVICE_API_KEY:" \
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
```

Expected shape (classification; values vary):

```json
{
  "result": {
    "prediction": 1,
    "probas": {"0": 0.15, "1": 0.85}
  }
}
```

For your own dataset, replace the feature names with the `features` list from `dt_model_summary` (Postman **0.4**), or copy a test query from **API Designer → endpoint → Test queries → add queries from dataset → Run test queries** — it generates the exact `{"features": {...}}` body. Batch scoring uses `…/predict-multi` with `{"items": [{"features": {...}}, ...]}` (Postman **3.2**). Debug GET: `…/predict-simple?feature=value&...` (Postman **3.3**).

---

## 4. Import into Postman

1. Postman → **Import** both files:
   - `postman/Dataiku_Mock_Scoring.postman_collection.json`
   - `postman/Dataiku_Mock_Scoring.postman_environment.json`
2. Select the environment **Dataiku Decision Tree Project (local)**.
3. Fill in the environment variables:

| Variable | Meaning | Example |
|---|---|---|
| `dss_url` | DSS Design node URL | `http://localhost:10000` |
| `dss_api_key` | DSS public API key (Bearer), needs `RUN_JOBS` | from DSS API keys |
| `project_key` | Dataiku project key | `MYPROJECT` |
| `training_scenario_id` | Training scenario ID | `train_decision_tree` |
| `input_dataset` | Dataset to train on | `sample_customers` |
| `target_column` | Target column (flag) | `churn_flag` |
| `api_url` | API node URL or Dev Server URL | `http://localhost:13000` |
| `service_id` | API Designer service ID | `decision-tree-api` |
| `api_key` | API Designer **service** API key (Basic username) | from service Security tab |
| `prediction_endpoint_id` | Prediction endpoint ID | `score` |
| `scenario_id` | Mock scenario ID (optional) | `mock_scoring_scenario` |
| `mock_endpoint_id` | Mock Python function endpoint ID (optional) | `mock-message` |

4. Requests, in order:

**Train / evaluate**
- **0.1** Trigger decision tree training → saves `training_trigger_id`, `training_trigger_run_id`
- **0.2** Resolve training scenario run → saves `training_run_id` (resend after a second if not started)
- **0.3** Get training run log → shows metrics + summary
- **0.4** Read model summary & metrics (`dt_model_summary`)

**Score**
- **3.1** POST `/predict` (single record)
- **3.2** POST `/predict-multi` (batch)
- **3.3** GET `/predict-simple` (debug)

**Optional mock from the first kit**
- **1.1–1.5** mock scenario trigger/log/project variable
- **2.1** mock Python function endpoint (create the `mock-message` endpoint in the same service with `dataiku/mock_python_function_endpoint.py` if you want it)

`postman/curl_examples.sh` has the same calls as curl commands.

---

## 5. Retraining / changing dataset or target

Just run the scenario again with new params (or new project variables), e.g.:

```json
{
  "input_dataset": "another_dataset",
  "target_column": "another_flag",
  "model_name": "decision_tree_model",
  "api_service_id": "decision-tree-api",
  "api_endpoint_id": "score",
  "prediction_type": "auto",
  "max_depth": 6,
  "min_samples_leaf": 10
}
```

- The Saved Model `decision_tree_model` gets a new active version; the existing Prediction endpoint keeps pointing at the same Saved Model id.
- `dt_model_summary` is overwritten with the new metrics/features.
- Each run creates a new Visual ML lab analysis (previous ones remain in the Lab for comparison if you want to delete them manually).
- Push/deploy the API service again (or restart Dev Server) to serve the new model version.
- If you change the target/features, update the feature keys in your `/predict` requests accordingly.

---

## 6. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Scenario fails: `Dataset '...' was not found` | Check `input_dataset` param / `dt_input_dataset`; dataset must exist in the project (exact name). |
| Scenario fails: `Target column '...' not found` | Fix `target_column` / `dt_target_column`; check dataset schema. |
| `No input dataset given` / `YOUR_` placeholder error | Pass trigger params or edit project variables. |
| `redeploy_to_flow` fails because existing Saved Model has no train recipe | Remove/rename the conflicting Saved Model or use a different `model_name`. |
| Training fails in Visual ML | Target may be constant, too many classes, or unsupported type; check scenario log for the DSS error. |
| `401` / `API Key not provided` on `/predict` | Basic auth: username = **service API key**, password empty. Restart/update deployment after changing auth. |
| `404` on `/predict` | Service/endpoint not deployed or not started; wrong `service_id`/`endpoint_id`/`api_url` (API node vs DSS node vs Dev Server port). |
| `/predict` still returns old predictions after retrain | Push/deploy a new service version (or restart Dev Server). Scenario only updates API Designer definitions. |
| Prediction error: missing/unknown features | Feature names/types must match `dt_model_summary.features`; categorical values sent as strings. Use API Designer Test queries to generate a valid body. |
| Decision tree overfits / poor metrics | Set `max_depth` (e.g. 3–8) and/or `min_samples_leaf` (e.g. 5–20) in trigger params or project variables, rerun. |
| `401/403` on scenario API calls | `dss_api_key` needs `RUN_JOBS` (and project read) permission; use `Authorization: Bearer <DSS_API_KEY>`. |
| Scenario log test fails right after trigger | Scenario is asynchronous; wait a second and resend 0.2/0.3. |
| Dev Server random port changes | Copy the current port from API Designer → Actions → Start Dev Server into `api_url`. |

---

## 7. Files in this kit

```
dataiku-api/
├── README.md
├── dataiku/
│   ├── 01_train_decision_tree_scenario.py     # Main scenario: train/evaluate/deploy/register API
│   ├── 02_create_api_service_endpoint.py      # Optional: manual service + endpoint helper
│   ├── 03_read_model_summary.py               # Optional: notebook summary/metrics reader
│   ├── project_variables.json                 # Project variable defaults
│   ├── mock_scenario.py                       # Optional mock scenario
│   └── mock_python_function_endpoint.py       # Optional mock message endpoint
├── examples/
│   ├── sample_customers.csv                   # Optional sample dataset (target: churn_flag)
│   └── score_payload.json                     # Sample /predict payload
└── postman/
    ├── Dataiku_Mock_Scoring.postman_collection.json
    ├── Dataiku_Mock_Scoring.postman_environment.json
    └── curl_examples.sh
```
