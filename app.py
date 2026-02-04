# %% IMPORTS

import logging
import os
import sys

import chainlit as cl
import vertexai
from chainlit.data.sql_alchemy import SQLAlchemyDataLayer
from chainlit.data.storage_clients.gcs import GCSStorageClient
from pythonjsonlogger import jsonlogger

# %% CONFIGS

AGENT_ENGINE_ID = os.environ["AGENT_ENGINE_ID"]

GOOGLE_CLOUD_PROJECT = os.environ["GOOGLE_CLOUD_PROJECT"]
GOOGLE_CLOUD_LOCATION = os.environ["GOOGLE_CLOUD_LOCATION"]

DATABASE_URL = os.environ["DATABASE_URL"]
STORAGE_BUCKET = os.environ["STORAGE_BUCKET"]

LOGGING_LEVEL = os.environ.get("LOGGING_LEVEL", "INFO").upper()

RESOURCE_NAME = f"projects/{GOOGLE_CLOUD_PROJECT}/locations/{GOOGLE_CLOUD_LOCATION}/reasoningEngines/{AGENT_ENGINE_ID}"

# %% LOGGING

formatter = jsonlogger.JsonFormatter(
    fmt="%(asctime)s %(levelname)s %(message)s %(name)s %(module)s %(lineno)d",
    rename_fields={"levelname": "severity", "asctime": "timestamp"},
    datefmt="%Y-%m-%dT%H:%M:%SZ",
)
handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(formatter)

logger = logging.getLogger()
logger.handlers.clear()
logger.addHandler(handler)
logger.setLevel(LOGGING_LEVEL)

# %% CLIENTS

try:
    storage = GCSStorageClient(bucket_name=STORAGE_BUCKET, project_id=GOOGLE_CLOUD_PROJECT)
    client = vertexai.Client(project=GOOGLE_CLOUD_PROJECT, location=GOOGLE_CLOUD_LOCATION)
    engine = client.agent_engines.get(name=RESOURCE_NAME)
except Exception as e:
    logger.error("Failed to initialize Vertex AI client or engine.", extra={"error": str(e)})
    engine = None

# %% DATA LAYER


@cl.data_layer
def get_data_layer():
    return SQLAlchemyDataLayer(conninfo=DATABASE_URL, storage_provider=storage)


# %% AUTHENTICATION


@cl.oauth_callback
def oauth_callback(
    provider_id: str,
    token: str,
    raw_user_data: dict[str, str],
    default_user: cl.User,
) -> cl.User | None:
    logger.info(
        "OAuth callback invoked.",
        extra={"provider_id": provider_id, "user": raw_user_data},
    )
    return default_user


# %% STARTERS


@cl.set_starters
async def set_starters():
    return [
        cl.Starter(
            label="Latest AI News",
            message="Search for the latest news in AI.",
        ),
        cl.Starter(
            label="Chainlit Docs",
            message="Find the documentation for Chainlit.",
        ),
        cl.Starter(
            label="SpaceX Launch",
            message="When is the next SpaceX launch scheduled?",
        ),
    ]


# %% HANDLERS


@cl.on_chat_start
async def on_chat_start():
    try:
        user_id = cl.user_session.get("user").identifier
        logger.info("Creating user session.", extra={"user_id": user_id})
        session = await engine.async_create_session(user_id=user_id)
        cl.user_session.set("session", session)
    except Exception as error:
        logger.error("Failed to create user session.", extra={"error": str(error)}, exc_info=True)
        await cl.Message(content=f"❌ Failed to create user session: {error}").send()


@cl.on_message
async def on_message(message: cl.Message):
    answer = cl.Message(content="")
    await answer.send()
    try:
        session = cl.user_session.get("session")
        user_id, session_id = session["userId"], session["id"]
        common_extra = {"user_id": user_id, "session_id": session_id}
        logger.info("Received message.", extra={"user_message": message.content} | common_extra)
        response_stream = engine.async_stream_query(
            user_id=user_id, message=message.content, session_id=session_id
        )
        async for chunk in response_stream:
            logger.info("Received chunk.", extra={"chunk": chunk} | common_extra)
            for part in chunk.get("content", {}).get("parts", []):
                text = part.get("text", "")
                if text:
                    await answer.stream_token(text)
                    await answer.update()
    except Exception as error:
        logger.error(
            "Error during message processing.",
            extra={"error": str(error)} | common_extra,
            exc_info=True,
        )
        error_msg = f"❌ Error: {error}"
        answer.content = error_msg
        await answer.update()
