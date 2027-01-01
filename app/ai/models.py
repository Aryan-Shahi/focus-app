"""Guidance about NVIDIA NIM models, shown next to the dropdown.

This list is advice only. IDs come from build.nvidia.com; availability and free-tier
limits change over time, so the page can refresh the real list from your NVIDIA account.
"""

MODELS = [
    {
        "id": "nvidia/nemotron-3-super-120b-a12b",
        "label": "Nemotron 3 Super 120B",
        "speed": "medium",
        "accuracy": "high",
        "best_for": ["todo", "syllabus"],
        "note": "Default. Strong at following structure; documented to work with guided JSON on NVIDIA's hosted API.",
    },
    {
        "id": "nvidia/nemotron-3-nano-30b-a3b",
        "label": "Nemotron 3 Nano 30B",
        "speed": "fast",
        "accuracy": "medium",
        "best_for": ["todo"],
        "note": "Fast and light. Good for tidying short, messy todo lists.",
    },
    {
        "id": "nvidia/llama-3.3-nemotron-super-49b-v1",
        "label": "Llama 3.3 Nemotron Super 49B",
        "speed": "medium",
        "accuracy": "high",
        "best_for": ["todo", "syllabus"],
        "note": "Reliable instruction following; a good second choice if the default is busy.",
    },
    {
        "id": "minimaxai/minimax-m2.7",
        "label": "MiniMax M2.7",
        "speed": "slow",
        "accuracy": "high",
        "best_for": ["syllabus"],
        "note": "Large reasoning model. Slower, but careful with long or messy syllabi.",
    },
    {
        "id": "google/gemma-4-31b-it",
        "label": "Gemma 4 31B",
        "speed": "fast",
        "accuracy": "medium",
        "best_for": ["todo"],
        "note": "Quick and tidy for everyday todo cleanup.",
    },
    {
        "id": "mistralai/mistral-small-4-119b-2603",
        "label": "Mistral Small 4 119B",
        "speed": "medium",
        "accuracy": "high",
        "best_for": ["syllabus"],
        "note": "Long context (256k); handy for very long syllabi.",
    },
]

RECOMMENDED = {
    "todo": "nvidia/nemotron-3-nano-30b-a3b",
    "syllabus": "nvidia/nemotron-3-super-120b-a12b",
}

TASK_ADVICE = {
    "todo": "Todo cleanup is easy: a fast model is usually enough.",
    "syllabus": "Syllabi are long and nested: prefer a larger, more accurate model, even if slower.",
}

# Google Gemini Developer API. All three: about 1M tokens in, 65k out.
GEMINI_MODELS = [
    {"id": "gemini-3.8-flash", "label": "Gemini 3.8 Flash", "speed": "medium", "accuracy": "high",
     "best_for": ['syllabus'], "note": "Google's stable Flash model; for long or messy text."},
    {"id": "gemini-3.5-flash-lite", "label": "Gemini 3.5 Flash-Lite", "speed": "fast", "accuracy": "medium",
     "best_for": ["todo"], "note": "Lighter and faster; for short todo lists."},
    {"id": "gemini-3.1-flash-lite", "label": "Gemini 3.1 Flash-Lite", "speed": "fast", "accuracy": "medium",
     "best_for": ["todo"], "note": "A second light option."},
]
