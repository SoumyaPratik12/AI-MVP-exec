import logging
from typing import Any

from config.settings import (
    OPENAI_API_KEY,
    OPENAI_MAX_OUTPUT_TOKENS,
    OPENAI_MODEL,
    OPENAI_REASONING_EFFORT,
    OPENAI_TEMPERATURE,
)

logger = logging.getLogger(__name__)


def _extract_output_text(response: Any) -> str:
    output_text = getattr(response, "output_text", "")
    if output_text:
        return output_text.strip()

    output_items = getattr(response, "output", []) or []
    chunks = []
    for item in output_items:
        contents = getattr(item, "content", []) or []
        for content in contents:
            text_value = getattr(content, "text", "")
            if text_value:
                chunks.append(text_value)

    if chunks:
        return "\n".join(chunks).strip()

    raise ValueError("OpenAI response did not include text output.")


def generate_text(system_prompt: str, user_prompt: str) -> str:
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError(
            "OpenAI SDK is not installed. Run `pip install -r requirements.txt` first."
        ) from exc

    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is not set.")

    client = OpenAI(api_key=OPENAI_API_KEY)

    request_kwargs = {
        "model": OPENAI_MODEL,
        "input": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_output_tokens": OPENAI_MAX_OUTPUT_TOKENS,
        "temperature": OPENAI_TEMPERATURE,
    }

    if OPENAI_MODEL.startswith("gpt-5"):
        request_kwargs["reasoning"] = {"effort": OPENAI_REASONING_EFFORT}

    logger.info("Calling OpenAI Responses API with model '%s'.", OPENAI_MODEL)
    response = client.responses.create(**request_kwargs)
    return _extract_output_text(response)
