
import os
import base64
import litellm

from dotenv import load_dotenv
from langfuse import Langfuse

# Load environment variables
load_dotenv()

# Read Langfuse credentials
public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
secret_key = os.getenv("LANGFUSE_SECRET_KEY")
otel_host = os.getenv("LANGFUSE_OTEL_HOST")

if not public_key or not secret_key:
    raise ValueError("Langfuse credentials are missing from .env")

if not otel_host:
    raise ValueError("LANGFUSE_OTEL_HOST is missing from .env")

# Configure OpenTelemetry endpoint
os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"] = (
    otel_host.rstrip("/") + "/api/public/otel"
)

# Configure HTTP Basic Authentication
auth_string = base64.b64encode(
    f"{public_key}:{secret_key}".encode("utf-8")
).decode("utf-8")

os.environ["OTEL_EXPORTER_OTLP_HEADERS"] = (
    f"Authorization=Basic {auth_string},"
    "x-langfuse-ingestion-version=4"
)

# Initialise Langfuse client
langfuse = Langfuse(
    public_key=public_key,
    secret_key=secret_key,
    base_url=os.getenv("LANGFUSE_BASE_URL")
)

# Enable LiteLLM OpenTelemetry tracing
litellm.callbacks = ["langfuse_otel"]


def flush_langfuse():
    langfuse.flush()


def shutdown_langfuse():
    langfuse.flush()
    langfuse.shutdown()
