# Chaigent

A demo application integrating [Chainlit](https://chainlit.io/) with [Vertex AI Agent Engine](https://docs.cloud.google.com/agent-builder/agent-engine/overview) This project showcases a search agent powered by [Gemini](https://ai.google.dev/gemini-api/docs/models) and [Google ADK](https://google.github.io/adk-docs/), capable of answering questions using Google Search.

User authentication is handled via [Google OAuth](https://developers.google.com/identity/protocols/oauth2), and conversation history is persisted using [Cloud SQL (PostgreSQL)](https://cloud.google.com/sql). The application interface is built with [Chainlit](https://chainlit.io/) and hosted on [Cloud Run](https://cloud.google.com/run).

## Screenshots

| Login | Home | Chat |
| :---: | :---: | :---: |
| ![Login](screenshots/login.png) | ![Home](screenshots/home.png) | ![Chat](screenshots/chat.png) |

## Online Demo

Access the live application here: **[https://chaigent.fmind.dev](https://chaigent.fmind.dev)**

> **Note**: The online demo may be unavailable because the database is shut down to save costs. For the best experience, we recommend deploying the application yourself using the instructions below.

## Prerequisites

Ensure you have the following installed on your system:

- [UV](https://github.com/astral-sh/uv) (for Python dependency management)
- [Just](https://github.com/casey/just) (command runner)
- [Google Cloud SDK](https://cloud.google.com/sdk) (gcloud CLI)
- Python >= 3.13

## Infrastructure Setup

Before deploying, you need to provision the necessary Google Cloud resources.

### 1. Storage & Database

Create a Google Cloud Storage bucket for artifacts and a Cloud SQL instance for the application database.

```bash
# Create a GCS bucket
gcloud storage buckets create gs://YOUR_BUCKET_NAME --location=us-central1

# Create a Cloud SQL instance
gcloud sql instances create chaigent \
    --database-version=POSTGRES_16 \
    --cpu=1 \
    --memory=4Gi \
    --region=us-central1

# Create the database and user
gcloud sql databases create chaigent --instance=chaigent
gcloud sql users create chaigent --instance=chaigent --password=YOUR_DB_PASSWORD
```

*Note: The demo uses a `db-f1-micro` tier, but for production, use at least `db-custom-1-3840`.*

### 2. Authentication (OAuth)

Configure Google OAuth to allow users to sign in.

1. Navigate to **APIs & Services > OAuth consent screen** in the Google Cloud Console.
2. Configure the consent screen (User Type: External).
3. Go to **Credentials > Create Credentials > OAuth client ID**.
4. Application type: **Web application**.
5. Add **Authorized redirect URIs**:
    - Local: `http://localhost:8000/auth/oauth/google/callback`
    - Production: `https://YOUR-APP-URL/auth/oauth/google/callback`
6. Save the **Client ID** and **Client Secret**.

### 3. Agent Engine

The Agent Engine is deployed using the `adk` CLI (via `just deploy-api`).

No initial manual provisioning is required, but you will need the `AGENT_ENGINE_ID` that is generated after the first deployment.

### 4. Configuration

To configure the project, copy the provided sample files and update them with your resource details:

```bash
cp .env.sample .env
cp engine.sample.env engine.env
cp run.env.sample.yaml run.env.yaml
```

Key variables to update include:

- `GOOGLE_CLOUD_PROJECT`: Your project ID.
- `STORAGE_BUCKET`: `gs://YOUR_BUCKET_NAME`.
- `DATABASE_URL`: `postgresql+asyncpg://USER:PASSWORD@/DB_NAME?host=/cloudsql/PROJECT:REGION:INSTANCE`.
- `OAUTH_GOOGLE_CLIENT_ID` & `OAUTH_GOOGLE_CLIENT_SECRET`: From Step 2.

## Development

This project uses `just` to manage common development tasks.

### 1. Authenticate

Authenticate with Google Cloud to access resources like Vertex AI and Cloud Storage.

```bash
just auth
```

### 2. Install Dependencies

Install the project dependencies and set up pre-commit hooks.

```bash
just install
```

### 3. Run Locally

You can run the different components locally for development.

Start the database (using Docker Compose):

```bash
just database
```

Run the Chainlit application (with hot-reload):

```bash
just app
```

Run the ADK API server (optional, if you want to test the agent engine processing locally):

```bash
just api
```

Run the ADK Web interface (for debugging agents):

```bash
just web
```

### Other Commands

- `just check`: Lint and format code.
- `just format`: Auto-format imports and code.
- `just pre-commit`: Run pre-commit hooks manually on all files.
- `just clean`: Remove temporary files and caches.
- `just clear`: Deep clean (remove virtual environment and lock file).
- `just requirements`: Export `requirements.txt` for the agent.
- `just down`: Stop and remove Docker containers.

## Deployment

The deployment is split into two parts: the Agent Engine (logic) and the Chainlit App (UI).

### 1. Deploy Agent Engine

This command deploys the agent logic to Vertex AI Agent Engine. It uses the `adk deploy` command under the hood, ensuring the environment config and requirements are correctly propagated.

```bash
just deploy-api
```

It performs the following:

- Generates `requirements.txt` for the agent.
- Deploys the agent to your Google Cloud project.
- Uses `engine.env` for environment variables.

### 2. Deploy Chainlit App

This command deploys the UI application to Google Cloud Run.

```bash
just deploy-app
```

It performs the following:

- Deploys the source code to Cloud Run service `chaigent` in `us-central1`.
- Uses `python313` base image.
- Sets environment variables from `run.env.yaml`.
- Configures resources (1 CPU, 512Mi Memory, min 0 / max 1 instances).
- Enables session affinity and allows unauthenticated access (authentication is handled at the app level via Chainlit).

### Full Deployment

To deploy both components in sequence:

```bash
just deploy
```

## Configuration Reference

The project relies on several environment variables across `.env`, `run.env.yaml`, and `engine.env`.

### Application Variables (`.env`, `run.env.yaml`)

| Variable | Description |
| :--- | :--- |
| `GOOGLE_CLOUD_PROJECT` | The ID of your Google Cloud Project. |
| `GOOGLE_CLOUD_LOCATION` | Region for the Vertex AI Agent Engine (e.g., `us-central1`). |
| `GOOGLE_CLOUD_RUN_LOCATION` | Region for the Cloud Run service (e.g., `us-central1`). |
| `AGENT_ENGINE_ID` | The ID of the deployed Vertex AI Agent Engine. |
| `STORAGE_BUCKET` | name of the GCS bucket (`gs://...`) for storing artifacts/files. |
| `DATABASE_URL` | Connection string for the Cloud SQL PostgreSQL database. |
| `CHAINLIT_AUTH_SECRET` | Secret key for signing Chainlit auth tokens (generate via `chainlit create-secret`). |
| `CHAINLIT_URL` | The public URL of the deployed application (or localhost for dev). |
| `OAUTH_GOOGLE_CLIENT_ID` | Google OAuth Client ID for authentication. |
| `OAUTH_GOOGLE_CLIENT_SECRET` | Google OAuth Client Secret for authentication. |
| `LOGGING_LEVEL` | Logging level (e.g., `INFO`, `DEBUG`). Default is `INFO`. |
| `STAGING_BUCKET` | (Optional) Bucket used during deployment staging. |
| `GOOGLE_GENAI_USE_VERTEXAI` | (Local) Set to `True` to force using Vertex AI instead of Google AI Studio (usually for local dev). |

### Engine Variables (`engine.env`)

These are specific to the Agent Engine runtime.

| Variable | Description |
| :--- | :--- |
| `GOOGLE_CLOUD_PROJECT` | The Google Cloud Project ID. |
| `GOOGLE_CLOUD_LOCATION` | Region for the Agent Engine. |
| `GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY` | Enable telemetry for the Agent Engine. |
| `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` | Capture message content in OpenTelemetry traces. |
