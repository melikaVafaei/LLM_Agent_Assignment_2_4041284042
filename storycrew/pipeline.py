"""Explicit multi-agent coordinator on top of AutoGen AgentChat.

    plan -> Author draft -> Editor review --(REVISE, max 2×)--> Author revision -> Editor review
         -> best approved draft -> Storyteller -> Editor final check -> output

Design guarantees
* termination: at most `max_revisions` author revisions and one storyteller retry;
* never unreviewed content: the output is always a version the Editor has seen;
* graceful degradation: once a first draft exists, no later failure can abort the run.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field

from autogen_agentchat.agents import AssistantAgent
from autogen_core import CancellationToken

from .agents import create_author, create_editor, create_storyteller
from .agents.author import initial_task, plan_task, revision_task
from .agents.editor import final_check_task, review_task
from .agents.storyteller import narrate_task
from .config import MAX_NARRATION_RETRIES, MAX_REVISIONS
from .metrics import story_stats
from .persian import fix_typography
from .retry import MAX_CALL_ATTEMPTS, backoff_seconds, is_transient
from .schemas import Draft, Review, StoryRequest, parse_review
from .tracing import Trace


@dataclass
class PipelineResult:
    output: dict                                   # exactly the assignment's JSON contract
    meta: dict = field(default_factory=dict)       # observability only (written to logs/)


def _tag(text: str, tag: str) -> str | None:
    import re
    m = re.search(rf"<{tag}>\s*(.*?)\s*</{tag}>", text or "", re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    m = re.search(rf"<{tag}>\s*(.*)", text or "", re.DOTALL | re.IGNORECASE)   # unclosed tag
    return m.group(1).strip() if m else None


def _parse_draft(text: str, fallback_title: str, fallback_moral: str = "") -> Draft | None:
    story = _tag(text, "story")
    if not story:
        return None
    import re
    story = re.sub(r"[*_#`]+", "", story)
    return Draft(title=fix_typography(_tag(text, "title") or fallback_title),
                 story=fix_typography(story),
                 moral=fix_typography(_tag(text, "moral") or fallback_moral))


async def _ask(agent: AssistantAgent, task: str, trace: Trace, label: str) -> str:
    """One task -> one agent -> text reply. The agent is reset first, so every call is explicit
    (everything it needs is in the task text) and therefore reproducible."""
    trace.add(f"{label} ← task for {agent.name}", task)
    for attempt in range(MAX_CALL_ATTEMPTS):
        await agent.on_reset(CancellationToken())
        try:
            result = await agent.run(task=task)
            break
        except Exception as e:
            if attempt == MAX_CALL_ATTEMPTS - 1 or not is_transient(e):
                raise
            wait = backoff_seconds(attempt)
            trace.add(f"{label} — transient provider error, retrying in {wait:.0f}s", repr(e))
            await asyncio.sleep(wait)
    reply = result.messages[-1].content
    reply = reply if isinstance(reply, str) else str(reply)
    trace.add(f"{label} → reply from {agent.name}", reply)
    return reply


async def _ask_draft(agent, task, trace, label, fallback_title, fallback_moral="") -> Draft:
    """Ask a writer agent; retry once if it ignored the tag format."""
    reply = await _ask(agent, task, trace, label)
    draft = _parse_draft(reply, fallback_title, fallback_moral)
    if draft is None:
        reply = await _ask(agent, task + "\n\nIMPORTANT: your previous reply had the wrong format. "
                                         "Reply ONLY with the required tags.", trace, label + " (format retry)")
        draft = _parse_draft(reply, fallback_title, fallback_moral)
    if draft is None:
        raise RuntimeError(f"{agent.name} did not return a parsable story")
    return draft


async def _review(editor, make_task, story: str, req: StoryRequest, trace: Trace, label: str,
                  mode: str, records: list) -> Review:
    """LLM rubric review + deterministic guards (we never trust the model to count)."""
    stats = story_stats(story, req)
    rv = parse_review(await _ask(editor, make_task(stats), trace, label), mode=mode)
    rv.stats = stats

    w = stats["words"]
    if w < req.lo or w > req.hi:
        delta = req.target - w
        rv.guard_issues.append(
            f"طول داستان {w} کلمه است ولی باید بین {req.lo} و {req.hi} کلمه باشد؛ "
            f"حدود {abs(delta)} کلمه {'اضافه' if delta > 0 else 'کم'} کن (هدف: {req.target}).")
    if stats["name_count"] == 0:
        rv.guard_issues.append(f"نام کودک («{req.name}») در داستان نیامده؛ او باید قهرمان یا همراه اصلی باشد.")
    if stats["avg_len"] > stats["avg_limit"]:
        rv.guard_issues.append(
            f"میانگین طول جمله {stats['avg_len']} کلمه است؛ برای سن {req.age} باید حدود {stats['avg_limit']} "
            "یا کمتر باشد. جمله‌های بلند را به چند جمله کوتاه بشکن.")
    if stats["latin"]:
        rv.guard_issues.append(f"داستان شامل حروف یا واژه‌های لاتین است ({', '.join(stats['latin'][:5])})؛ "
                               "همه را با معادل فارسی بنویس.")
    if rv.guard_issues:
        rv.verdict = "REVISE"

    records.append({"label": label, "mode": mode, "approved": rv.approved, "verdict": rv.verdict,
                    "score": rv.score, "scores": rv.scores, "must_fix": len(rv.must_fix),
                    "guard_issues": len(rv.guard_issues), "words": w})
    trace.add(f"{label} — parsed decision",
              f"approved={rv.approved} verdict={rv.verdict} score={rv.score}/100 scores={rv.scores}\n"
              f"weak_dims={rv.weak_dims}\nguard_issues={rv.guard_issues}\nmust_fix={rv.must_fix}\n"
              f"suggestions={rv.suggestions}\nstats={stats}")
    return rv


def _best(candidates):
    return max(candidates, key=lambda c: c[1].effective_score)


async def run_pipeline(raw_input: dict, model_client, log_path=None, echo=None,
                       max_revisions: int = MAX_REVISIONS) -> PipelineResult:
    t0 = time.time()
    req = StoryRequest.from_raw(raw_input)
    trace = Trace(log_path, echo)
    trace.add("Normalised request (privacy-filtered)", req.brief())

    author, editor, storyteller = (create_author(model_client), create_editor(model_client),
                                   create_storyteller(model_client))
    title0 = f"ماجرای {req.name}"
    records: list[dict] = []

    # ---------------- planning (non-fatal) -------------------------------
    plan = None
    try:
        plan = _tag(await _ask(author, plan_task(req), trace, "Plan"), "plan")
    except Exception as e:
        trace.add("Planning skipped", repr(e))

    # ---------------- Author <-> Editor refinement loop -------------------
    draft = await _ask_draft(author, initial_task(req, plan), trace, "Draft 1", title0, req.moral)
    candidates: list[tuple[Draft, Review]] = []
    approved, polish, revisions = None, [], 0

    for round_no in range(max_revisions + 1):
        try:
            rv = await _review(editor, lambda st, d=draft: review_task(req, d, st), draft.story, req,
                               trace, f"Review of draft {round_no + 1}", "draft", records)
        except Exception as e:                       # editor unavailable: keep the best we have
            trace.add("Editor unavailable", repr(e))
            approved = _best(candidates)[0] if candidates else draft
            break
        candidates.append((draft, rv))
        if rv.approved:
            approved, polish = draft, rv.suggestions
            trace.add("Decision", f"Draft {round_no + 1} APPROVED by Editor.")
            break
        if round_no == max_revisions:
            break
        trace.add("Decision", f"Draft {round_no + 1} needs revision → back to Author "
                              f"(revision {round_no + 1}/{max_revisions}).")
        try:
            draft = await _ask_draft(author, revision_task(req, draft, rv.feedback, round_no + 1,
                                                           rv.stats["words"]),
                                     trace, f"Draft {round_no + 2}", draft.title, draft.moral or req.moral)
            revisions += 1
        except Exception as e:
            trace.add("Author revision failed", repr(e))
            break

    if approved is None:                              # cap reached or a failure: best available version
        approved, best_rv = _best(candidates)
        polish = best_rv.suggestions
        trace.add("Decision", f"No approval; best available draft chosen (effective score "
                              f"{best_rv.effective_score}).")

    # ---------------- Storyteller + final Editor check --------------------
    final, used_storyteller, rejection = approved, False, None
    try:
        for attempt in range(MAX_NARRATION_RETRIES + 1):
            narrated = await _ask_draft(storyteller, narrate_task(req, approved, polish, rejection),
                                        trace, f"Narration {attempt + 1}", approved.title)
            rv = await _review(editor, lambda st, n=narrated: final_check_task(req, approved, n, st),
                               narrated.story, req, trace, f"Final check {attempt + 1}", "final", records)
            if rv.approved:
                final = Draft(narrated.title, narrated.story, approved.moral)
                used_storyteller = True
                trace.add("Decision", "Storyteller version APPROVED in final check.")
                break
            rejection = rv.feedback
    except Exception as e:
        trace.add("Storyteller stage failed", repr(e))
    if not used_storyteller:
        trace.add("Decision", "Using the Editor-approved draft (Storyteller version unavailable/rejected).")

    output = {"story_id": req.story_id, "title": final.title, "story": final.story,
              "moral": final.moral or req.moral, "age_range": req.age_range}
    meta = {"story_id": req.story_id, "revisions": revisions, "used_storyteller": used_storyteller,
            "planned": plan is not None, "reviews": records,
            "final_words": story_stats(final.story, req)["words"], "seconds": round(time.time() - t0, 1)}
    try:
        u = model_client.total_usage()
        meta["tokens"] = {"prompt": u.prompt_tokens, "completion": u.completion_tokens}
    except Exception:
        pass
    trace.add("Final output", str(output))
    return PipelineResult(output, meta)
