"""Shared model profiles for the API and the opt-in gateway check."""

import os

from dotenv import load_dotenv

load_dotenv()

# Keep chat and embedding IDs paired so a profile change switches both.
PROFILES = {
    "open": ("deepseek/deepseek-v4.1-flash-1214", "alibaba/qwen3-embedding-8b"),
    "proprietary": ("openai/gpt-5.2", "voyage/voyage-4-large"),
}


# Select the chat and embedding pair from the environment, defaulting
# to the open pair so local runs use the intended models.
def profile() -> str:
    """Reject misspelled profile names before a request can incur charges."""
    name = os.getenv("MODEL_PROFILE", "open")
    if name not in PROFILES:
        raise ValueError("Unknown MODEL_PROFILE. Choose open or proprietary.")
    return name


# Check the profile before connecting the live chatbot. This keeps
# the proprietary pair reserved for deliberate comparison runs.
def gateway_options() -> dict:
    """Allow only the approved open models and avoid automatic paid retries."""
    if profile() != "open":
        raise ValueError("Live calls are restricted to MODEL_PROFILE=open.")
    return gateway_connection()


# Load the gateway key and connection limits shared by both model
# clients. Disable automatic retries to avoid paying for repeated calls.
def gateway_connection() -> dict:
    """Share connection settings with the explicitly invoked comparison runner."""
    key = os.getenv("AI_GATEWAY_API_KEY", "").strip()
    if not key:
        raise ValueError("Set AI_GATEWAY_API_KEY in .env.")
    return {
        "api_key": key,
        "base_url": "https://ai-gateway.vercel.sh/v1",
        "max_retries": 0,
        "timeout": 45,
    }
