# https://just.systems/man/en/
# REQUIRES

gcloud := require("gcloud")
git := require("git")
uv := require("uv")

# SETTINGS

set dotenv-load := true
set unstable := true

# ENVIRONS

export UV_ENV_FILE := ".env"

# VARIABLES

AGENT := "chaigent"

# DEFAULTS

# display help
default:
    @just --list

# TASKS

# run API server
api:
    uv run adk api_server --reload --reload_agents

# run chainlit app
app: database
    uv run chainlit run --watch app.py --port=8080

# authenticate to GCP
auth:
    gcloud auth login --update-adc

# lint code and format
check:
    uv run ruff check {{ AGENT }}
    uv run ruff format --check {{ AGENT }}

# clean temporary files
clean:
    rm -rf .ruff_cache/
    find . -type f -name '*.py[co]' -delete
    find . -type d -name __pycache__ -exec rm -r {} \+

# clear environment files
[confirm]
clear: clean
    rm -f uv.lock
    rm -rf .venv/

# start database container
database:
    docker compose up -d database

# stop all the containers and remove orphans
down:
    docker compose down --remove-orphans

# deploy both API and app
deploy: deploy-api deploy-app

# deploy to Agent Engine
deploy-api: requirements
    uv run adk deploy agent_engine {{ AGENT }} {{ env('AGENT_ENGINE_ID', '') && "--agent_engine_id=" + env('AGENT_ENGINE_ID') }} \
        --trace_to_cloud \
        --env_file=engine.env \
        --project=$GOOGLE_CLOUD_PROJECT \
        --region=$GOOGLE_CLOUD_LOCATION \
        --staging_bucket=$STAGING_BUCKET \
        --requirements_file={{ AGENT }}/requirements.txt \
        --agent_engine_config_file={{ AGENT }}/.agent_engine_config.json

# deploy to Cloud Run
deploy-app:
    gcloud run deploy $GOOGLE_CLOUD_PROJECT \
        --region=$GOOGLE_CLOUD_RUN_LOCATION \
        --project=$GOOGLE_CLOUD_PROJECT \
        --base-image=python313 \
        --min-instances=0 \
        --max-instances=1 \
        --concurrency=10 \
        --memory=512Mi \
        --cpu=1 \
        --timeout=30 \
        --session-affinity \
        --ingress=all \
        --allow-unauthenticated \
        --env-vars-file=run.env.yaml \
        --source .

# format imports/code
format:
    uv run ruff check --select=I --fix {{ AGENT }}
    uv run ruff format {{ AGENT }}

# install dependencies
install:
    uv sync
    uv run pre-commit install

# run pre-commit hooks
pre-commit:
    uv run pre-commit run --all-files

# export requirements
requirements:
    uv export --no-hashes --no-header --no-annotate --no-emit-project --output-file={{ AGENT }}/requirements.txt

# run ADK interface
web:
    uv run adk web --a2a --reload --reload_agents
