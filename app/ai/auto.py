"""Auto Choose: fixed rules pick the model order (no extra AI call), with limited fallback."""
import time
from collections import Counter

from app.ai import client as ai_client

AUTO = "auto"
MAX_TRIES = 4
TIME_BUDGET = 240  # seconds; no new attempt starts after this
LONG_TEXT = 4000   # characters

# Short todo lists: fast, cheaper models first.
LIGHT = [
    "nvidia/nemotron-3-nano-30b-a3b", "gemini-3.5-flash-lite", "google/gemma-4-31b-it",
    "gemini-3.1-flash-lite", "nvidia/nemotron-3-super-120b-a12b", "gemini-3.8-flash",
]
# Syllabi and long text: stronger models with long context first.
HEAVY = [
    "nvidia/nemotron-3-super-120b-a12b", "gemini-3.8-flash", "mistralai/mistral-small-4-119b-2603",
    "nvidia/llama-3.3-nemotron-super-49b-v1", "gemini-3.5-flash-lite", "minimaxai/minimax-m2.7",
]


def provider_of(model: str) -> str:
    return "gemini" if ai_client.is_gemini(model) else "nvidia"


def candidates(kind: str, text: str, ready: list[str], first_provider: str = "", preferred: dict = {}) -> list[str]:
    """Models to try, best first, limited to providers that have a key."""
    heavy = kind == "syllabus" or len(text) > LONG_TEXT
    order = list(HEAVY if heavy else LIGHT)
    # a model the user saved in Settings goes ahead of the others from that provider
    for provider, model in preferred.items():
        if model:
            at = next((i for i, m in enumerate(order) if provider_of(m) == provider), len(order))
            if model in order:
                order.remove(model)
            order.insert(at, model)
    order = [m for m in order if provider_of(m) in ready]
    return sorted(order, key=lambda m: provider_of(m) != first_provider) if first_provider else order


def run(models: list[str], call):
    """Returns (result, model used, failed models). A provider is dropped once it cannot help."""
    failed, strikes, dead = [], Counter(), set()
    started = time.monotonic()
    last = None
    for model in models:
        provider = provider_of(model)
        if provider in dead:
            continue
        if len(failed) >= MAX_TRIES or time.monotonic() - started > TIME_BUDGET:
            break
        try:
            return call(model), model, failed
        except ai_client.AIError as exc:
            last = exc
            failed.append((model, exc.message))
            if exc.kind in ("auth", "connection"):
                dead.add(provider)
            elif exc.kind in ("rate", "rejected"):  # twice in a row means it is not the model
                strikes[provider, exc.kind] += 1
                if strikes[provider, exc.kind] >= 2:
                    dead.add(provider)
    if last is None:
        raise ai_client.AIError(503, "No AI key is set. Add one on the Settings page.", "auth")
    summary = " | ".join(f"{m}: {why}" for m, why in failed)
    raise ai_client.AIError(last.status_code, "Auto Choose could not complete the request. " + summary, last.kind)
