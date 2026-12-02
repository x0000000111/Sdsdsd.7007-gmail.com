# Direct Google Cloud read-only connector

SAADA's Google Cloud connector uses Google's Application Default Credentials
(ADC) and calls the Cloud Resource Manager v3 project metadata endpoint directly.
It does not use browser automation or a third-party browsing intermediary.

## Install

```bash
python -m pip install -r requirements-google-cloud.txt
```

## Authenticate in the runtime

Configure ADC in the environment where SAADA runs. For local development,
Google's documented user ADC flow is:

```bash
gcloud auth application-default login
```

For production, prefer a dedicated workload identity or service account attached
to the runtime. Do not put downloaded service-account keys, OAuth refresh tokens,
or access tokens in source control, chat, or a .env file committed to Git.

The identity needs only permission to view the selected project's metadata
(for example, a narrowly scoped project-view permission). The connector requests
the `cloud-platform.read-only` OAuth scope. Organization policy and IAM may still
deny access; the connector does not attempt to elevate permissions.

## Use

```python
from saada.connectors.google_cloud_readonly import GoogleCloudReadOnlyConnector

connector = GoogleCloudReadOnlyConnector("YOUR_PROJECT_ID")
project = connector.get_project()
print(project.get("projectId"), project.get("state"))
```

The connector accepts one validated project ID and performs one fixed HTTPS GET
with a 15-second timeout. It has no methods for creating resources, enabling APIs,
changing IAM, changing billing, deleting data, or deploying workloads.

## Verification

```bash
python -m pip install -r requirements-google-cloud.txt pytest
python -m pytest -q tests/test_google_cloud_readonly.py
```

This is a connector implementation, not proof of a live Google account connection.
A real runtime still needs ADC setup and an authorized identity. No Google Cloud
resource or project setting is changed by these steps.
