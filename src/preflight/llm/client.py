from typing import TYPE_CHECKING

from preflight.llm.prompt import SYSTEM_PROMPT

# Only for the type hint below, so anthropic stays optional at runtime.
if TYPE_CHECKING:
    import anthropic

MODEL = "claude-opus-5-5"
MAX_TOKENS = 16000


class ExplainError(Exception):
    """Raised when Claude's explanation can't be fetched."""


def explain(prompt: str, client: "anthropic.Anthropic | None" = None) -> str:
    """Send the prompt to Claude and return its explanation."""
    # Imported here because anthropic is an optional extra.
    try:
        import anthropic
    except ImportError:
        raise ExplainError(
            "--explain needs the anthropic package. "
            "Install it with: pip install -e \".[llm]\""
        ) from None

    if client is None:
        client = anthropic.Anthropic()

        # Without credentials the SDK fails with a bare TypeError, so check
        # the same three fields first.
        if (
            client.api_key is None
            and client.auth_token is None
            and client.credentials is None
        ):
            raise ExplainError(
                "No Anthropic API key found. "
                "Set the ANTHROPIC_API_KEY environment variable."
            )

    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": "low"},
        )
    except anthropic.AuthenticationError:
        raise ExplainError(
            "The Anthropic API key was rejected. Check ANTHROPIC_API_KEY."
        ) from None
    except anthropic.RateLimitError:
        raise ExplainError(
            "Rate limited by the Anthropic API. Try again later."
        ) from None
    except anthropic.APIStatusError as exc:
        raise ExplainError(
            f"The Anthropic API returned an error ({exc.status_code}): {exc.message}"
        ) from None
    except anthropic.APIConnectionError:
        raise ExplainError(
            "Could not reach the Anthropic API. Check your connection."
        ) from None

    if response.stop_reason == "refusal":
        raise ExplainError("Claude declined to explain these results.")

    # The reply can also hold thinking blocks; keep only the text.
    text = "".join(block.text for block in response.content if block.type == "text")

    if not text.strip():
        raise ExplainError("Claude returned an empty explanation.")

    return text.strip()
