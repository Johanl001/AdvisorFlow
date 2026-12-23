import os

from dotenv import load_dotenv

load_dotenv()

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "nvidia/nemotron-550b")
OPENROUTER_BASE_URL = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

# Baseline minutes an advisor spends on each CRM step manually.
# Replace these with times you measured yourself.
BASELINE_MINUTES = {
    "find_client": 2,
    "log_interaction": 3,
    "create_task": 2,
    "draft_reply": 6,
}
