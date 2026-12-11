"""Storyteller agent: turns the approved story into a lively read-aloud narration."""
from autogen_agentchat.agents import AssistantAgent

from ..config import load_prompt
from ..schemas import Draft, StoryRequest


def create_storyteller(model_client) -> AssistantAgent:
    return AssistantAgent(name="Storyteller", model_client=model_client,
                          description="Performs the approved story as a warm read-aloud narration.",
                          system_message=load_prompt("storyteller"))


def narrate_task(req: StoryRequest, approved: Draft, polish: list | None = None,
                 rejection: list | None = None) -> str:
    extra = ""
    if polish:
        notes = "\n".join(f"- {x}" for x in polish)
        extra += ("\nPOLISH NOTES from the Editor (language-level only: repeated words, awkward phrases, a "
                  f"preachy moral line). Apply them while narrating, WITHOUT changing the plot:\n{notes}\n")
    if rejection:
        fb = "\n".join(f"{i}. {x}" for i, x in enumerate(rejection, 1))
        extra += ("\nYour previous narration was REJECTED by the Editor. Fix these points while staying "
                  f"faithful to the approved story:\n{fb}\n")
    return ("Turn the APPROVED story below into a read-aloud narration. "
            "Do not change events, characters, moral or ending.\n\n"
            f"REQUEST BRIEF:\n{req.brief()}\n\n"
            f"APPROVED STORY:\n<title>{approved.title}</title>\n<story>\n{approved.story}\n</story>\n{extra}\n"
            "Reply using exactly the <title>, <story> format.")
