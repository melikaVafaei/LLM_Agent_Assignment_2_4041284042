"""Editor agent: rubric-based quality control with actionable feedback."""
from autogen_agentchat.agents import AssistantAgent

from ..config import load_prompt
from ..metrics import format_stats
from ..schemas import Draft, StoryRequest


def create_editor(model_client) -> AssistantAgent:
    return AssistantAgent(name="Editor", model_client=model_client,
                          description="Scores drafts against the rubric and gives concrete feedback.",
                          system_message=load_prompt("editor"))


def review_task(req: StoryRequest, draft: Draft, stats: dict) -> str:
    return ("MODE: DRAFT_REVIEW\n\n"
            f"REQUEST BRIEF:\n{req.brief()}\n\n{format_stats(stats, req)}\n\n"
            "AUTHOR'S DRAFT:\n"
            f"<title>{draft.title}</title>\n<story>\n{draft.story}\n</story>\n<moral>{draft.moral}</moral>\n\n"
            "Return only the JSON object.")


def final_check_task(req: StoryRequest, approved: Draft, narrated: Draft, stats: dict) -> str:
    return ("MODE: FINAL_CHECK\n\n"
            f"REQUEST BRIEF:\n{req.brief()}\n\n{format_stats(stats, req)}\n\n"
            "APPROVED VERSION (reference):\n"
            f"<title>{approved.title}</title>\n<story>\n{approved.story}\n</story>\n\n"
            "STORYTELLER'S READ-ALOUD VERSION (to check):\n"
            f"<title>{narrated.title}</title>\n<story>\n{narrated.story}\n</story>\n\n"
            "Verify content preservation, constraints and safety. Return only the JSON object.")
