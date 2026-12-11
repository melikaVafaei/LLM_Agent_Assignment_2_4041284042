# Report — StoryCrew: a three-agent system for personalised children's stories

Author: Melika Vafaei (4041284042)

## 1. Architecture

Three `AssistantAgent`s (AutoGen AgentChat) share one model client but have separate names and system
messages (`prompts/`). An explicit coordinator in `storycrew/pipeline.py` controls the order of calls, the
text hand-offs, the revision counter and termination.

```mermaid
flowchart TD
  I[Input JSON] --> N[Privacy filter + request safety screening]
  N --> P[Author: plan] --> A[Author: draft]
  A --> M[Code: measurements and guards] --> E[Editor: rubric review]
  E -->|APPROVE| S[Storyteller]
  E -->|REVISE, revision < 2| A
  E -->|REVISE, cap reached| B[Best-scoring draft] --> S
  S --> F[Editor: final check]
  F -->|APPROVE| O[Output JSON]
  F -->|rejected twice| X[Approved draft] --> O
```

| Agent | Responsibility | Receives | Produces |
|---|---|---|---|
| Author | plan, draft, revisions | request brief, plan, must-fix list | `<title>/<story>/<moral>` |
| Editor | rubric scoring, feedback, final check | brief, measurements, draft | JSON: verdict, 7 scores, `must_fix`, `suggestions` |
| Storyteller | read-aloud performance | approved draft + polish notes | `<title>/<story>` |

## 2. Design decisions

1. **Explicit coordinator instead of GroupChat.** Deterministic order, exact round control, simple logging.
2. **Stateless calls.** Each agent is reset before every call and receives everything it needs in the task
   text, so runs are reproducible and logs are self-contained.
3. **Rubric-aligned Editor.** Seven dimensions with the weights of the course rubric. The total is computed in
   code; approval requires no `must_fix`, safety at full score, no dimension under 70 % of its weight and a
   total ≥ 88/100. This aligns the optimisation loop with how the work is graded.
4. **Two feedback channels.** Blocking `must_fix` items go back to the Author; non-blocking `suggestions` go to
   the Storyteller as polish notes, so minor remarks are used instead of silently dropped.
5. **Deterministic guards.** Word range, presence of the child's name and average sentence length per age are
   measured by code; violations force a revision with exact numbers (e.g. "add ≈ 40 words"). The Editor sees
   the same measurements, plus the most repeated content words.
6. **Planning step.** The Author plans characters, five beats with word budgets, where each required element
   appears and how the creative direction is used; this improves coherence and length control.
7. **Creative direction.** A hash of the request picks a narrative device (e.g. refrain, set-up/pay-off,
   rule of three) and a sensory focus, producing distinctive yet reproducible stories.
8. **Safety and privacy.** Requests are screened by whole-word matching (so «جنگل» ≠ «جنگ»); unsafe
   must-include items are removed and replaced by safe alternatives; only first name, age and interests are
   used and logged.
9. **Rate-limit resilience.** Gateways may allow only a few requests per ~24 s. Transient errors (429/503/timeouts) are
   retried with exponential back-off (8/16/32 s) in addition to the SDK's retries; non-transient errors are not retried.
10. **Persian-script guard.** Latin words that occasionally slip into the story are detected by code and force a revision.
11. **Typography repair.** Deterministic fixes for Persian half-spaces, punctuation spacing and Arabic letter
   variants.

## 3. Refinement-cycle control

At most **two** Author revisions (so at most three Editor reviews). When the cap is reached, the draft with the
highest *effective score* (rubric total minus penalties for guard violations and must-fix items; unsafe drafts
are heavily penalised) is selected. The Storyteller gets one retry after a rejected final check; otherwise the
Editor-approved draft is output. Any API error after the first draft falls back to the best reviewed version.
Hence the loop always terminates, and the output is always a version the Editor has seen.

## 4. Limitations

- Persian quality depends on the underlying model; small models are weaker.
- Word counting is whitespace-based; interest and forbidden-term matching is lexical.
- The Editor is an LLM and can still miss subtle issues or score generously.
- Each story costs 5–10 model calls (plan, draft, review, optional revisions, narration, final check).

## 5. Failure analysis (real run, case `public_01`, first version of the system)

**Observation.** The Editor *approved* the first draft with a score of 91 while listing three language remarks:
the word «بزرگ» used four times, «مهربان» overused, and a slogan-like moral sentence. The first version had a
single `feedback` field and an approve/reject verdict, so those remarks were **never applied** — the Editor's
feedback had no effect on the output.

**Root cause.** No distinction between blocking problems and polish suggestions.

**Fix.** (a) `must_fix` vs `suggestions` channels; (b) rubric-weighted scoring computed in code with a weak-
dimension rule; (c) measurement of repeated content words shown to the Editor; (d) a style checklist in the
Author prompt (limit repetition, show the moral through events); (e) polish notes passed to the Storyteller.

**Second observation.** The provider returned `503` several times. The client retries up to five times and the
pipeline degrades gracefully, so the run still completed.

## 6. Evidence of the Editor improving the Author's draft

A real excerpt (Draft 1 → Editor feedback → Draft 2 → Editor decision) is generated from the logs with
`python tools/extract_review_cycle.py logs/<story_id>.md` into `docs/review_cycle_example.md`.
Aggregate per-case metrics (length, sentence length, revisions, tokens, latency) are in `examples/RESULTS.md`.
