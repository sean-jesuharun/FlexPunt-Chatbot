"""Opt-in connectivity test. Never execute a model-requested action."""

import math

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from backend.config import PROFILES, gateway_options


def echo(value: str) -> str:
    """Return a test string unchanged."""
    return value


def check() -> None:
    """Verify one tool request and one embedding using only the open profile."""
    try:
        options = gateway_options()
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    chat, embedding = PROFILES["open"]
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
