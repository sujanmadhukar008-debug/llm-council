"""Configuration for the LLM Council."""

import os
from dotenv import load_dotenv

load_dotenv()

# OpenRouter API key
OPENROUTER_API_KEY = OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")


# =========================
# MODEL CONFIGURATION
# =========================

# Council members (parallel responders + rankers)
COUNCIL_MODELS = [
    # OpenAI (fast + reliable)
    "openai/gpt-4o-mini",

    # Anthropic (strong reasoning)
    "anthropic/claude-3.5-sonnet",

    # Meta (open-weight reasoning)
    "meta-llama/llama-3.1-70b-instruct",

    # Meta smaller variant (diversity, cheaper)
    "meta-llama/llama-3.1-8b-instruct",

    # Google (NOT preview, stable)
    "google/gemini-1.5-pro",

    # Google fast model
    "google/gemini-1.5-flash",
]

# Chairman model (FINAL SYNTHESIS ONLY)
CHAIRMAN_MODEL = "openai/gpt-4o-mini"



# OpenRouter API endpoint
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

# Data directory for conversation storage
DATA_DIR = "data/conversations"
