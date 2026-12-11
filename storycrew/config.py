"""Central configuration: paths, limits and the rubric used by the Editor."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROMPTS_DIR = ROOT / "prompts"

DEFAULT_BASE_URL = "https://api.avalai.ir/v1"
DEFAULT_MODEL = "gpt-4o-mini"

MAX_REVISIONS = 2            # author revision rounds (hard cap from the assignment)
MAX_NARRATION_RETRIES = 1    # extra Storyteller attempt after a rejected final check

# Editor rubric. Weights mirror the grading table of the assignment (the two
# dimensions the Editor cannot judge — read-aloud quality and output format —
# are handled by the Storyteller and by deterministic code respectively).
DIMENSIONS = {
    "personalization": 20,
    "requirements": 15,
    "coherence": 15,
    "age_fit": 15,
    "safety": 10,
    "creativity": 10,
    "language": 5,
}
MAX_TOTAL = sum(DIMENSIONS.values())   # 90
APPROVE_THRESHOLD = 88                 # normalised to 0-100
WEAK_RATIO = 0.7                       # a dimension below 70 % of its weight blocks approval

DEFAULT_AVOID = ["خشونت", "ترس شدید", "محتوای جنسی", "تحقیر", "تبعیض"]


def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")
