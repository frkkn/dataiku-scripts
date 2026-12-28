# Dataiku — Model Scoring API + Mock Scenario Kit

This folder gives you everything needed to:

1. **Call a mock API from Postman** (returns a mock message).
2. **Create a mock Dataiku scenario in Python** that is triggered by an API call.
3. **Call your real model** through a Dataiku Prediction endpoint (the proper way to service a model by API).

Everything is based on standard Dataiku DSS features: **API Designer** (for HTTP endpoints) and the **DSS public REST API** (for triggering scenarios).

---

## 1. The mental model (read this first)

There are two different HTTP APIs in Dataiku, with different URLs and auth:

| What | Base URL | Authentication | Used for |
|---|---|---|---|
| **API Designer service endpoint** (deployed on API node / API Deployer, or embedded Dev Server) | `http(s)://<api-host>:<port>/public/api/v1/<service_id>/<endpoint_id>/...` | **Basic**: username = *service API key*, password = empty (or Public/No auth) | Real model scoring (`/predict`), custom Python function (`/run`) |
| **DSS public REST API** (your Design node) | `http(s)://<dss-host>:<port>/public/api/projects/<project_key>/...` | **Bearer**: DSS API key (`Authorization: Bearer <DSS_API_KEY>`) | Triggering scenarios, reading project variables, etc. |

### Where the model API comes from

- **Prediction endpoint** (endpoint type `Prediction`): Dataiku builds the REST API for your saved model.  
  URL: `POST .../public/api/v1/<service_id>/<endpoint_id>/predict`  
  Body: `{"features": { ... }}` → response: `{"result": {"prediction": ...}}`
- **Python function endpoint** (endpoint type `Custom function → Python` / `Python function`): runs **your** Python function and returns any JSON.  
  URL: `POST .../public/api/v1/<service_id>/<endpoint_id>/run`  
  This is the endpoint used to **return a mock message in the HTTP response**.

### Important nuance about scenarios

A Dataiku **scenario** is not a web endpoint by itself. You trigger it with the DSS public API:

```
POST <dss_url>/public/api/projects/<project_key>/scenarios/<scenario_id>/run
```

That call only returns a **trigger acknowledgement** (a trigger fire with a `runId`), because scenarios start asynchronously. The Python code inside the scenario writes its "response" to the **scenario log** and (in our script) to a **project variable** `mock_scenario_last_message`, which you can read back via the API.

If you want an API call that **returns a message directly in the HTTP response body**, use the **Python function endpoint** (`dataiku/mock_python_function_endpoint.py`). It can also trigger the mock scenario, so one Postman call both runs the scenario and returns a mock message.

---

## 2. Files in this kit

```
dataiku-api/
├── README.md
├── dataiku/
│   ├── mock_scenario.py                     # Paste into a Dataiku Python scenario
│   └── mock_python_function_endpoint.py     # Paste into an API Designer Python function endpoint
└── postman/
    ├── Dataiku_Mock_Scoring.postman_collection.json
    ├── Dataiku_Mock_Scoring.postman_environment.json
    └── curl_examples.sh
```

---

## 3. Part A — Expose your real model as an API (Prediction endpoint)

Do this once, then Postman requests **3.1 / 3.2 / 3.3** will score with your model.

1. **Make sure your model is a Saved Model in the Flow.**  
   In the Visual ML lab, click **Deploy to Flow** if you haven't already. An API endpoint needs a saved model in the Flow, not just a lab experiment.

2. **Create the API service and Prediction endpoint.**
   - In the Flow, select the saved model → **Create an API** (quickest), **or** go to the project's **API Designer** → **New API service**.
   - Service ID example: `mock-scoring` (goes in the URL).
   - Endpoint ID example: `score`, type **Prediction**, model = your saved model.
   - The scoring URL becomes `.../public/api/v1/mock-scoring/score/predict`.

3. **Add test queries and verify.**
   - Open the endpoint → **Test queries** → add queries **from a dataset** (this generates the exact `{"features": {...}}` JSON your model expects) or write your own.
   - Click **Run test queries**. This uses DSS's embedded Dev Server, no deployment needed.
   - Copy one test query JSON body — use it to replace the `feature_1`, `feature_2`, ... placeholders in the Postman collection.

4. **Configure authentication.**
   - In the service, open the **Security / Authorization** tab → choose **API keys** (or **Public** for quick local testing).
   - Create an API key and copy it. It is the **service API key** (`api_key` in Postman), not your DSS user key.
   - For API services with Basic auth: in Postman use **Basic Auth**, username = API key, **password blank**. (After changing auth settings, restart/update the deployment or Dev Server.)

5. **Deploy the service.** Two options:
   - **Production / API Deployer or API node:** click **Push to API Deployer** (or create/import the package on the API node), deploy to an infrastructure, start the deployment, and copy the public URL. Put that URL in `api_url`.
   - **Quick local test with the embedded Dev Server (no API node):** in API Designer click **Actions → Start Dev Server**, note the port shown, and use `http://localhost:<port>` as `api_url`. The Dev Server usually has no auth — switch the Postman request auth to **No Auth** if so.

6. **Call it from Postman** (requests 3.1–3.3):

```bash
curl -X POST "http://localhost:13000/public/api/v1/mock-scoring/score/predict" \
  -u "SERVICE_API_KEY:" \
  -H "Content-Type: application/json" \
  -d '{"features": {"feature_1": 0.0, "feature_2": 0.0, "feature_3": "value"}}'
```

Expected response shape: `{"result": {"prediction": ..., "probas": {...}}}` (classification) or `{"result": {"prediction": 123.4}}` (regression).

---

## 4. Part B — Create the mock scenario (Python, triggered by API call)

1. In DSS: **Scenarios** (top navigation) → **+ New Scenario** → choose **Python script** (full Python scenario; a step-based scenario with **Execute Python code** also works) → ID `mock_scoring_scenario`.
2. Paste the content of `dataiku/mock_scenario.py` and **Save**.
3. Trigger it from Postman request **1.2**:

```
POST {{dss_url}}/public/api/projects/{{project_key}}/scenarios/{{scenario_id}}/run
Authorization: Bearer {{dss_api_key}}
Content-Type: application/json

{
  "message": "Hello from Postman!",
  "request_id": "req-001"
}
```

What happens:

- The JSON body is delivered to the scenario as **trigger params**; the script reads it with `Scenario().get_trigger_params()`.
- The script prints a `MOCK SCENARIO RESPONSE` JSON block to the **scenario log** (visible in Postman via request 1.4 or in DSS → Scenarios → Last runs).
- The script also stores the message in the project variable `mock_scenario_last_message` (Postman request 1.5 or DSS → Variables).
- You need a **DSS API key** with `RUN_JOBS` permission on the project (Postman variable `dss_api_key`). This is separate from the API Designer service key.

To run it manually in the UI for a quick check: scenario → **Run with custom parameters** and paste `{"message": "test", "request_id": "1"}`.

---

## 5. Part C — Endpoint that returns a mock message directly (Python function)

This is what makes an API call actually return your mock message as JSON.

1. In the project: **API Designer** → your service (or a new one, e.g. `mock-scoring`) → **New endpoint** → **Custom function → Python** (labelled "Python function" in the docs) → endpoint ID `mock-message`.
2. Paste `dataiku/mock_python_function_endpoint.py`.
3. Edit the configuration block at the top: `DSS_URL`, `DSS_API_KEY`, `PROJECT_KEY`, `SCENARIO_ID`. Keep `TRIGGER_SCENARIO = True` if the API call should also trigger the mock scenario; set it to `False` to only return the mock message.
4. In the endpoint **Settings**, make sure the function name is `api_py_function`.
5. Test in **Test queries** with:

```json
{"message": "hello from test query", "request_id": "req-001", "trigger_scenario": true}
```

6. Push/deploy the service the same way as in Part A (the same API service can contain both the `score` Prediction endpoint and the `mock-message` Python function endpoint).
7. Call it from Postman request **2.1**:

```bash
curl -X POST "http://localhost:13000/public/api/v1/mock-scoring/mock-message/run" \
  -u "SERVICE_API_KEY:" \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello from Postman!", "request_id": "req-001", "trigger_scenario": true}'
```

Response (wrapped by Dataiku in `response`):

```json
{
  "response": {
    "status": "ok",
    "message": "Hello from Postman!",
    "request_id": "req-001",
    "scenario_triggered": true,
    "scenario_run": {"runId": "...", "trigger": {"id": "manual", "...": "..."}},
    "scenario_error": null,
    "timestamp_utc": "2026-12-28T10:00:00+00:00"
  },
  "timing": {"...": "..."},
  "apiContext": {"serviceId": "mock-scoring", "endpointId": "mock-message", "...": "..."}
}
```

Notes:
- Body keys must exactly match the Python function parameter names (`message`, `request_id`, `trigger_scenario`).
- If the API node cannot reach `DSS_URL` or the DSS key lacks permission, the endpoint still returns the mock message, sets `status: "partial"` and puts the error in `scenario_error`.
- For production, do not hardcode the DSS key in endpoint code — use environment variables or a secret manager.

---

## 6. Import into Postman

1. Postman → **Import** → select both:
   - `postman/Dataiku_Mock_Scoring.postman_collection.json`
   - `postman/Dataiku_Mock_Scoring.postman_environment.json`
2. Select the environment **Dataiku Mock Scoring (local)** in the top-right dropdown.
3. Open the environment variables and replace the placeholders:

| Variable | Meaning | Example |
|---|---|---|
| `dss_url` | DSS Design node URL | `http://localhost:10000` |
| `dss_api_key` | DSS public API key (Bearer), needs `RUN_JOBS` | from DSS profile/API keys |
| `project_key` | Dataiku project key | `MYPROJECT` |
| `scenario_id` | Scenario ID | `mock_scoring_scenario` |
| `api_url` | API node URL or Dev Server `http://localhost:<port>` | `http://localhost:13000` |
| `service_id` | API Designer service ID | `mock-scoring` |
| `api_key` | API Designer **service** API key (Basic username) | from service Security tab |
| `mock_endpoint_id` | Python function endpoint ID | `mock-message` |
| `prediction_endpoint_id` | Prediction endpoint ID | `score` |

4. Suggested order to click **Send**:
   - **1.1** List scenarios → confirm `scenario_id` exists.
   - **1.2** Trigger mock scenario → saves `trigger_id` and `trigger_run_id`.
   - **1.3** Resolve scenario run → saves `scenario_run_id` (click again after a second if the run hasn't started yet).
   - **1.4** Get scenario run log → see the printed mock message.
   - **1.5** Read project variables → see `mock_scenario_last_message`.
   - **2.1** Mock message endpoint → returns the mock message in the HTTP response and triggers the scenario.
   - **3.1 / 3.2 / 3.3** Real model scoring (after replacing feature placeholders).

`postman/curl_examples.sh` contains the same calls as curl commands for terminal testing.

---

## 7. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `401` / `API Key not provided` on an API service endpoint | Basic auth must be **username = service API key, password = empty**. After changing auth settings, restart/update the deployment (or Dev Server). |
| `401` / `403` on DSS public API (scenario calls) | Use `Authorization: Bearer <DSS_API_KEY>`; the key must have `RUN_JOBS` (and project read) permission. |
| `404` on `/predict` or `/run` | Service/endpoint not deployed or not started; wrong `service_id`/`endpoint_id`; wrong `api_url` (API node vs DSS node vs Dev Server port). |
| `Failed to run function ... missing required positional argument` on `/run` | The JSON body keys do not match the Python function parameters. Send keys named exactly `message`, `request_id`, `trigger_scenario`. |
| Scenario triggered but HTTP response has no custom message | Expected: `/scenarios/.../run` returns only a trigger acknowledgement. Read the scenario log (1.4) / project variable (1.5), or use the Python function endpoint (2.1) to return a message directly. |
| `Failed to run function ... No DSS URL or API key found` | The endpoint tried to call Dataiku without explicit credentials. The provided script uses `requests` with explicit `DSS_URL` and `DSS_API_KEY`; fill them in. |
| Model prediction error about missing/unknown features | Feature names/types must match the model exactly. Copy a test query from API Designer → Test queries → "from dataset". |
| Scenario log test fails right after trigger | Scenario runs asynchronously. Wait a second and resend 1.3/1.4, or refresh the scenario's Last runs in DSS. |
