"""Calls NVIDIA NIM (OpenAI-compatible API) and returns validated structured data.

Only the backend talks to NVIDIA. The model name is always a parameter.
"""
import json
import re
from typing import Type, TypeVar

import openai
from openai import OpenAI
from pydantic import BaseModel, ValidationError

from app.config import settings

T = TypeVar("T", bound=BaseModel)


class AIError(Exception):
    """An error with a message that is safe to show the user."""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def get_client() -> OpenAI:
    if not settings.nvidia_api_key:
        raise AIError(503, "NVIDIA_API_KEY is not set. Add it to your .env file and restart the server.")
    return OpenAI(
        base_url=settings.nvidia_base_url,
        api_key=settings.nvidia_api_key,
        timeout=120,
        max_retries=1,
    )


def extract_json(text: str) -> dict:
    """Finds the JSON object in a model reply (handles <think> blocks and code fences)."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found in the reply")
    return json.loads(text[start : end + 1])


def chat_json(model: str, system: str, user: str, schema: Type[T], max_attempts: int = 3) -> T:
    """Asks the model for JSON matching `schema`, validates it with Pydantic, retries on bad output.

    First tries NVIDIA's guided JSON (top-level `guided_json`). If the model or server
    rejects that parameter, it falls back to prompt-only JSON automatically.
    """
    client = get_client()
    json_schema = schema.model_json_schema()
    messages = [
        {
            "role": "system",
            "content": system
            + "\nReply with ONLY a JSON object matching this JSON schema. No commentary, no markdown.\n"
            + json.dumps(json_schema),
        },
        {"role": "user", "content": user},
    ]
    use_guided = True
    attempts = 0

    while attempts < max_attempts:
        kwargs = dict(model=model, messages=messages, temperature=0.2, max_tokens=8192)
        if use_guided:
            kwargs["extra_body"] = {"guided_json": json_schema}
        try:
            response = client.chat.completions.create(**kwargs)
        except (openai.BadRequestError, openai.UnprocessableEntityError) as exc:
            if use_guided:
                use_guided = False  # this model/server doesn't support guided JSON; retry without
                continue
            raise AIError(400, f"The model rejected the request: {exc}")
        except openai.NotFoundError:
            raise AIError(400, f"Model '{model}' was not found. Pick another model in the dropdown.")
        except (openai.AuthenticationError, openai.PermissionDeniedError):
            raise AIError(502, "NVIDIA rejected the API key or this model is not allowed for it.")
        except openai.RateLimitError:
            raise AIError(429, "NVIDIA rate limit reached. Wait a bit or pick a different model.")
        except openai.APITimeoutError:
            raise AIError(504, "The model took too long to answer. Try again or pick a faster model.")
        except openai.APIConnectionError:
            raise AIError(502, "Could not reach the NVIDIA API. Check your internet connection.")
        except openai.APIStatusError as exc:
            raise AIError(502, f"NVIDIA API error ({exc.status_code}).")

        attempts += 1
        reply = response.choices[0].message.content or ""
        try:
            return schema.model_validate(extract_json(reply))
        except (ValueError, ValidationError) as exc:
            messages = messages + [
                {"role": "assistant", "content": reply[:4000]},
                {
                    "role": "user",
                    "content": f"That reply was not valid ({str(exc)[:300]}). "
                    "Reply again with ONLY the corrected JSON object.",
                },
            ]

    raise AIError(502, "The model did not return valid structured output after several tries. Try again or pick another model.")
