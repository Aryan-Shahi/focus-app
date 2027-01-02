"""Calls NVIDIA NIM (OpenAI-compatible API) and returns validated structured data.

Only the backend talks to NVIDIA. The model name is always a parameter.
"""
import json
import re
import time
from typing import Optional, Type, TypeVar

import openai
from openai import OpenAI
from pydantic import BaseModel, ValidationError

from app.config import settings

T = TypeVar("T", bound=BaseModel)
REPAIR_DEADLINE = 150  # seconds


class AIError(Exception):
    """An error with a message that is safe to show the user."""

    def __init__(self, status_code: int, message: str, kind: str = "other"):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.kind = kind  # used by Auto Choose to decide what to try next


def get_client(api_key: str = "") -> OpenAI:
    api_key = api_key or settings.nvidia_api_key
    if not api_key:
        raise AIError(503, "NVIDIA_API_KEY is not set. Add it to your .env file and restart the server.", "auth")
    return OpenAI(
        base_url=settings.nvidia_base_url,
        api_key=api_key,
        timeout=120,
        max_retries=0,  # a hidden retry doubled the longest wait
    )


def get_gemini_client(api_key: str = "") -> OpenAI:
    """Gemini through Google's OpenAI-compatible endpoint."""
    api_key = api_key or settings.gemini_api_key
    if not api_key:
        raise AIError(503, "GEMINI_API_KEY is not set. Add it to your .env file and restart the server.", "auth")
    return OpenAI(
        base_url=settings.gemini_base_url,
        api_key=api_key,
        timeout=120,
        max_retries=0,  # a hidden retry doubled the longest wait
    )


def is_gemini(model: str) -> bool:
    # NVIDIA ids look like "vendor/name"; Google's are plain "gemini-..."
    return model.startswith("gemini-")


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


def chat_json(model: str, system: str, user: str, schema: Type[T], max_attempts: int = 3, api_key: Optional[str] = None) -> T:
    """Asks the model for JSON matching `schema`, validates it with Pydantic, retries on bad output.

    First tries NVIDIA's guided JSON (top-level `guided_json`). If the model or server
    rejects that parameter, it falls back to prompt-only JSON automatically.
    """
    gemini = is_gemini(model)
    provider = "Gemini" if gemini else "NVIDIA"
    get = get_gemini_client if gemini else get_client
    client = get(api_key) if api_key else get()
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
    use_guided = not gemini  # guided_json is NVIDIA-only
    attempts = 0
    started = time.monotonic()

    while attempts < max_attempts:
        if attempts and time.monotonic() - started > REPAIR_DEADLINE:
            break  # don't keep the user waiting to repair bad output
        kwargs = dict(model=model, messages=messages, temperature=0.2, max_tokens=16384 if gemini else 8192)
        if use_guided:
            kwargs["extra_body"] = {"guided_json": json_schema}
        try:
            response = client.chat.completions.create(**kwargs)
        except (openai.BadRequestError, openai.UnprocessableEntityError) as exc:
            if use_guided:
                use_guided = False  # this model/server doesn't support guided JSON; retry without
                continue
            if gemini:  # Gemini also answers 400 for an invalid key; don't echo the response
                raise AIError(400, "Gemini rejected the request. Check your API key and the model.", "rejected")
            raise AIError(400, f"The model rejected the request: {exc}", "rejected")
        except openai.NotFoundError:
            raise AIError(400, f"Model '{model}' was not found. Pick another model in the dropdown.", "model")
        except (openai.AuthenticationError, openai.PermissionDeniedError):
            raise AIError(502, f"{provider} rejected the API key or this model is not allowed for it.", "auth")
        except openai.RateLimitError:
            raise AIError(429, f"{provider} rate limit or quota reached. Wait a bit or pick a different model.", "rate")
        except openai.APITimeoutError:
            raise AIError(504, "The model took too long to answer. Try again or pick a faster model.", "timeout")
        except openai.APIConnectionError:
            raise AIError(502, f"Could not reach the {provider} API. Check your internet connection.", "connection")
        except openai.APIStatusError as exc:
            raise AIError(502, f"{provider} API error ({exc.status_code}).", "server")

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

    raise AIError(502, "The model did not return valid structured output after several tries. Try again or pick another model.", "output")
