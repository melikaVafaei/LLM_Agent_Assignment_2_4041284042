# StoryCrew — Multi-Agent Personalised Children's Stories

**LLM Agents · Assignment 2** — Melika Vafaei · Student ID 4041284042

StoryCrew turns a child's profile and story request into a personalised, age-appropriate Persian story.
Three independent [AutoGen AgentChat](https://microsoft.github.io/autogen/) agents — **Author**, **Editor** and
**Storyteller** — cooperate through an explicit Python coordinator that controls hand-offs, feedback, the
revision cap and termination.

## Highlights

- **Rubric-aligned Editor.** The Editor scores seven dimensions whose weights mirror the grading table
  (personalization 20, requirements 15, coherence 15, age fit 15, safety 10, creativity 10, language 5).
  The total is computed by code, and a weak dimension blocks approval.
- **Plan → write → review → revise.** The Author first plans characters, beats and a per-beat word budget,
  then writes. Feedback is split into blocking `must_fix` items (returned to the Author) and non-blocking
  `suggestions` (passed to the Storyteller as polish notes).
- **Deterministic guards, not LLM guesses.** Word count, child's name, and average sentence length per age
  are measured by code; the Editor receives these measurements and violations force a revision.
- **Persian-only output.** A code guard rejects Latin-script words that slip into the story (unless they come from the request, e.g. a Latin child name).
- **Safety and privacy by design.** The request is screened before any model sees it, unsafe elements are
  replaced with safe alternatives, and only first name, age and interests are ever used or logged.
- **Distinct stories.** A deterministic creative direction (narrative device + sensory focus) is derived
  from each request, so stories avoid generic templates yet remain reproducible.
- **Graceful degradation.** After the first draft exists no later failure aborts the run; the pipeline falls
  back to the best Editor-reviewed version. It always terminates and never emits unreviewed content.
- **Rate-limit aware.** Transient provider errors (429/503/timeouts) are retried with exponential back-off on top of the SDK's own
  retries, which matters for gateways that allow only a few requests per ~24 s window.
- **Observability.** Every agent message is logged to `logs/<story_id>.md`; a `.meta.json` records scores,
  revisions, token usage and latency.
- **Persian typography repair.** Common LLM errors (`می کرد`, `آن ها`, spacing around punctuation, Arabic
  letter variants) are fixed deterministically.

## Architecture

```mermaid
flowchart TD
  I[Input JSON] --> N[Privacy filter + request safety screening]
  N --> P[Author: plan]
  P --> A[Author: draft]
  A --> M[Code: measurements and guards]
  M --> E[Editor: rubric review]
  E -->|APPROVE| S[Storyteller: read-aloud version]
  E -->|REVISE, revision < 2| A
  E -->|REVISE, cap reached| B[Pick best-scoring draft] --> S
  S --> F[Editor: final check]
  F -->|APPROVE| O[Output JSON]
  F -->|rejected twice| X[Fallback: approved draft] --> O
```

## Quick start

Python 3.10+ is required.

```bash
python -m venv .venv
.venv\Scripts\activate              # Windows
# source .venv/bin/activate         # Linux / macOS
python -m pip install -r requirements.txt
```

### Configuration

StoryCrew uses environment variables to configure the language model connection and generation parameters.

Before running the application, create a local environment file based on the provided example:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Open the `.env` file and provide your AvalAI API key:

```env
AVALAI_API_KEY=your_actual_api_key
```

The following environment variables are supported:

| Variable | Required | Default | Description |
|---|---|---|---|
| `AVALAI_API_KEY` | Yes | — | API key used to authenticate with AvalAI. |
| `AVALAI_BASE_URL` | No | `https://api.avalai.ir/v1` | OpenAI-compatible API endpoint. |
| `MODEL_NAME` | No | `gpt-4o-mini` | Language model used by all three agents. |
| `TEMPERATURE` | No | `0.8` | Controls the randomness of generated responses. |
| `LLM_TIMEOUT` | No | `180` | Maximum time allowed for each model request, in seconds. |
| `RETRY_BASE_DELAY` | No | `8` | Initial delay in seconds for retrying temporary API errors. |
| `REASONING_EFFORT` | No | — | Optional reasoning level for supported reasoning models. |

The application loads environment variables from the local `.env` file using `python-dotenv`.

The `.env` file contains private credentials and must not be committed to the repository. The `.env.example` file is provided as a configuration template and does not contain any real API credentials.

The model name and API endpoint can be adjusted according to the models available through the configured provider.
### Run

```bash
python main.py --input input.json --output output.json
```

Optional flags: `--debug` (echo agent messages), `--max-revisions 2`, `--log-dir logs`.

## Input / output contract

Input (`input.json`):

```json
{
  "story_id": "public_01",
  "child": {"first_name": "آراد", "age": 7, "interests": ["فضا", "دایناسورها"],
            "character_favorite": "ربات مهربان", "reading_level": "ابتدایی"},
  "story_request": {"theme": "دوستی و همکاری", "moral": "کمک خواستن نشانه ضعف نیست",
                    "setting": "یک ایستگاه فضایی", "target_word_count": 450,
                    "include_must": ["یک دایناسور کوچک", "پایان امیدوارکننده"],
                    "avoid": ["خشونت", "ترس شدید", "مرگ"]}
}
```

`target_word_count` may be a number (±10 %) or a range such as `"400-500"` / `"۴۰۰ تا ۵۰۰"`.

Output (`output.json`) — exactly these keys, in this order:

```json
{"story_id": "public_01", "title": "…", "story": "…", "moral": "…", "age_range": "6-8"}
```

## Evaluating and testing

```bash
python tests/test_pipeline.py                 # offline suite (replay client, no key needed)  — or: pytest -q
python run_examples.py                        # run all examples, self-check, write examples/RESULTS.md
python run_examples.py 01 03                  # selected examples only
python tools/check_output.py examples/input_01.json examples/output_01.json
python tools/extract_review_cycle.py logs/public_03.md   # Author→Editor→Author evidence from a real log
python tools/view_story.py examples/output_01.json       # readable right-to-left page in the browser
```

`check_output.py` verifies the contract (keys, order, `story_id`, `age_range`) and measurable criteria
(length range, child's name, interests, sentence length for the age, forbidden terms).

## Results

Measured on the example cases by `python run_examples.py` (table refreshed automatically; full copy in `examples/RESULTS.md`):

<!-- RESULTS:START -->
| case | status | words (range) | avg sentence | name× | revisions | storyteller | tokens | seconds |
|---|---|---|---|---|---|---|---|---|
| 01 | PASS | 469 (405-495) | 7.0 | 9 | 0 | True | 10539/3607 | 502.9 |
| 03 | RUN ERROR | - (-) | - | - | - | - | -/- | - |
| 05 | RUN ERROR | - (-) | - | - | - | - | -/- | - |
<!-- RESULTS:END -->

## Project layout

```
main.py                    CLI entry point
storycrew/
  pipeline.py              coordinator: plan, revision loop, guards, fallbacks
  agents/                  author.py · editor.py · storyteller.py (agent factories + task builders)
  schemas.py               StoryRequest, Draft, rubric-based Review
  metrics.py               deterministic measurements (words, sentences, repeats, interests)
  safety.py  creative.py   request screening · deterministic creative direction
  persian.py               normalisation and typography repair
  llm.py  config.py        model client from env · limits and rubric weights
  retry.py                 transient-error policy (429/503/timeouts)
.github/workflows/         CI: offline tests on every push
  tracing.py               markdown interaction log
prompts/                   system message of each agent
examples/                  10 public cases + a safety test; generated outputs and RESULTS.md
logs/                      interaction logs (agent-to-agent hand-offs, feedback, revisions)
docs/                      evidence generated from real runs
tests/  tools/             offline tests · evaluation helpers
report.md                  architecture, design decisions, limitations, failure analysis
```

## Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `AVALAI_API_KEY is not set` | set the variable in the *same* terminal you run from, or create `.env` |
| `404` / model not found | wrong `MODEL_NAME` for your provider |
| `429` | provider rate limit — retried automatically (8 → 16 → 32 s); raise `RETRY_BASE_DELAY` if it persists |
| `503` | transient provider overload — retried automatically (SDK retries + back-off) |
| Garbled Persian in the terminal | use `tools/view_story.py` or open the JSON in an editor |

## Limitations

Quality depends on the underlying model's Persian. Word counting is whitespace-based. The Editor is an LLM
and can still miss subtle issues; deterministic guards reduce, but do not remove, that risk. See `report.md`.

## Acknowledgements

Built with Microsoft AutoGen (AgentChat). AI-assisted tooling was used for coding, prompt design and debugging,
as permitted by the assignment.
