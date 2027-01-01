"""Opt-in connectivity test. Never execute a model-requested action."""

import math
import os

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from backend.config import PROFILES, profile


def echo(value: str) -> str:
    """Return a test string unchanged."""
    return value


def check() -> None:
    """Verify one tool request and one embedding using only the open profile."""
    # Check the profile before constructing either client to prevent paid upgrades.
    if profile() != "open":
        raise SystemExit("Live checks are restricted to MODEL_PROFILE=open.")
    key = os.getenv("AI_GATEWAY_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set AI_GATEWAY_API_KEY in .env to run the live check.")
    chat, embedding = PROFILES["open"]
    # Disable automatic retries so a failed probe cannot silently spend more credits.
    options = {
        "api_key": key,
        "base_url": "https://ai-gateway.vercel.sh/v1",
        "max_retries": 0,
        "timeout": 45,
    }
    stage = chat
    try:
        # Ask DeepSeek for a predictable tool call. Inspect it without running it.
        model = ChatOpenAI(model=chat, **options).bind_tools([echo])
        reply = model.invoke("Call echo exactly once with value 'ready'.")
        calls = reply.tool_calls
        if (
            len(calls) != 1
            or calls[0]["name"] != "echo"
            or calls[0]["args"] != {"value": "ready"}
        ):
            raise SystemExit("Unexpected tool call. Expected echo(value='ready').")
        print(f"{chat} returned the expected tool request.")

        # Send plain text to Qwen rather than tokens from an OpenAI tokenizer.
        stage = embedding
        encoder = OpenAIEmbeddings(
            model=embedding, check_embedding_ctx_length=False, **options
        )
        vector = encoder.embed_query("When is my shift?")
        # A zero vector has no direction for cosine search. Dimension must also
        # match the selected Qwen model before we can build a collection.
        if (
            len(vector) != 4096
            or not all(map(math.isfinite, vector))
            or not any(vector)
        ):
            raise SystemExit(
                f"Unexpected embedding. Received {len(vector)} dimensions."
            )
        print(f"{embedding} returned {len(vector)} finite dimensions.")
    except Exception as exc:  # noqa: BLE001 - provider errors may contain secrets
        raise SystemExit(
            f"{stage} failed ({type(exc).__name__}). Check access and credits."
        ) from None


if __name__ == "__main__":
    check()
