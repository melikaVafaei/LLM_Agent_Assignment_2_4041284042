"""Author agent: plans, drafts and revises the story."""
from autogen_agentchat.agents import AssistantAgent

from ..config import load_prompt
from ..schemas import Draft, StoryRequest


def create_author(model_client) -> AssistantAgent:
    return AssistantAgent(name="Author", model_client=model_client,
                          description="Plans, writes and revises the children's story.",
                          system_message=load_prompt("author"))


def plan_task(req: StoryRequest) -> str:
    return ("MODE: PLAN\nDesign the story BEFORE writing it. Reply with a <plan>…</plan> block only.\n\n"
            f"REQUEST BRIEF:\n{req.brief()}")


def initial_task(req: StoryRequest, plan: str | None) -> str:
    plan_txt = f"\nYOUR APPROVED PLAN (follow it, including the word budget per beat):\n{plan}\n" if plan else ""
    return ("MODE: INITIAL_DRAFT\nWrite the first draft of the story for this child.\n\n"
            f"REQUEST BRIEF:\n{req.brief()}\n{plan_txt}\n"
            "Reply using exactly the <title>, <story>, <moral> format.")


def revision_task(req: StoryRequest, draft: Draft, issues: list, round_no: int, word_count: int) -> str:
    fb = "\n".join(f"{i}. {x}" for i, x in enumerate(issues, 1))
    return (f"MODE: REVISION (round {round_no})\n"
            "The Editor found blocking problems in your previous draft. Fix EVERY item and return the "
            "improved full story.\n\n"
            f"REQUEST BRIEF:\n{req.brief()}\n\n"
            f"YOUR PREVIOUS DRAFT (currently {word_count} words):\n"
            f"<title>{draft.title}</title>\n<story>\n{draft.story}\n</story>\n<moral>{draft.moral}</moral>\n\n"
            f"EDITOR FEEDBACK (must fix):\n{fb}\n\n"
            "Reply using exactly the <title>, <story>, <moral> format.")
