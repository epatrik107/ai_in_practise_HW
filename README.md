# LLM-generated question bank with a quality check

AI in Practice, BME MSc 2026, homework **#16** (assignment text: [ASSIGNMENT.md](ASSIGNMENT.md)).

The bank contains **150 exam questions from 150 different slides across all seven lectures**. Each question has a generated answer, a verdict from an LLM judge and my own rating. The judge and I agreed on **81 of 150 questions (54%)**.

On the [live page](https://epatrik107.github.io/ai_in_practise_HW/), you can filter by lecture, question type, judge verdict and human rating. Expand a question’s details to check the source slide, the judge’s reasoning and my explanation for any human FAIL.

## Revision after feedback

I kept the original 40 RAG questions and added 110 questions from the other six lectures.

| | First submission | Revised submission |
|---|---:|---:|
| Lectures | 1 | 7 |
| Distinct source slides | 40 | 150 |
| Words of slide text | 2,291 | 12,528 |
| Questions | 40 | 150 |
| Questions with human ratings | 20 | 150 |

## Data and selection

| Lecture | Main topics | Questions |
|---|---|---:|
| `01_intro` | Dual processing, cognitive biases, working memory | 5 |
| `02_intro_to LLMs_Prompt_E` | LLM architecture and training, tokenization, attention, prompting | 21 |
| `04_RAG` | Retrieval augmented generation, hybrid search, RAG triad, reranking | 40 |
| `agentic` | Workflows, tools, MCP, memory, safety | 21 |
| `agentic_cont` | Agent loops, harnesses, MCP/A2A, security, evaluation, training | 21 |
| `demo_NLP_Pipeline_Report_2` | Sentiment analysis, annotation and evaluation on the Enron corpus | 21 |
| `object detection` | IoU, precision and recall, mAP, two-stage detectors, YOLO | 21 |
| **Total** | | **150** |

The original RAG questions (Q1–Q40) cover the 40 slides with the most text. For the other lectures, I excluded slides with fewer than 20 words, copyright notices and reference lists. The introduction had five eligible slides, so I included them all. For each remaining lecture, I selected 21 slides at evenly spaced positions through the deck.

Each slide contributes one question. When a slide had several candidates, I chose the question type used least often so far in that lecture, breaking ties by the original order. Selection used neither the judge’s verdict nor my rating. The `original_id` field links each question to its original rating.

## How it works

| Step | What happens | Model |
|---|---|---|
| `generate` | Extract slide text with `pypdf`. Generate a short-answer question and a reference answer for each selected slide that has no question yet. The three types are **recall** (fact or definition), **understanding** (why or how) and **application** (apply a concept to a scenario). | `qwen2.5:7b` |
| `judge` | For each question the judge sees the source slide, the question and the answer. It returns a short reasoning, then `PASS` or `FAIL`. | `llama3.1:8b` |
| `rate` | I record a PASS or FAIL for each question and explain each FAIL. The interactive command hides the judge's verdict and skips questions that already have a human rating. | human |
| `report` | Compare the judge with my ratings using a confusion matrix, raw agreement and Cohen's kappa. Calculate PASS rates by lecture and question type. | — |

**PASS criteria for both the judge and the human reviewer**

1. The question is clear and can be answered from the source slide alone.
2. The answer is correct and every claim in it is supported by the slide.

### Evaluation design

- **The judge is a different model than the generator.** An LLM tends to rate its own output favourably (self-preference bias).
- **The judge reasons before giving its verdict.** The JSON schema puts `reasoning` before `verdict`, so the verdict is conditioned on the explanation.
- **Temperature 0 and a fixed seed**, so reruns give the same output. Every step is resumable and only does the missing work.
- **Human ratings.** In [data/questions.json](data/questions.json), `human` stores my verdict and `human_reason` stores my explanation for a FAIL. The automatic verdict and reasoning stay under `judge`.
- **Cohen's kappa** adjusts raw agreement for the agreement expected by chance given each reviewer's PASS and FAIL rates. The formula is κ = (pₒ − pₑ) / (1 − pₑ), where pₒ is observed agreement and pₑ is expected agreement.
- **Bootstrap interval.** The report resamples question pairs with replacement 2,000 times and takes the 2.5th and 97.5th percentiles of κ. The interval describes variation across questions in this bank. Questions within a lecture may still be correlated.

## Usage

To reproduce the results from the committed ratings, run the following commands with Python 3.10 or later. Then open [localhost:8000](http://localhost:8000).

```bash
python3 qbank.py report      # regenerates data/report.json from data/questions.json
python3 -m doctest qbank.py  # checks the kappa calculation
python3 -m http.server
```

To generate missing questions for the selected slides, install [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com) and put the course PDFs in `slides/`. The lecture PDFs are excluded from this repository. Each step skips completed items.

```bash
ollama pull qwen2.5:7b && ollama pull llama3.1:8b
uv run qbank.py generate
uv run qbank.py judge
uv run qbank.py rate
uv run qbank.py report
```

## Results

The judge passed **64 of 150** questions (42.7%). I passed **121 of 150** (80.7%). We agreed on **81 of 150** (54%), with **Cohen’s κ = 0.16** (95% bootstrap interval 0.05–0.26). See the [full report](data/report.json).

| | Human PASS | Human FAIL | Total |
|---|---:|---:|---:|
| Judge PASS | 58 | 6 | 64 |
| Judge FAIL | 63 | 23 | 86 |
| **Total** | **121** | **29** | **150** |

The judge caught **23 of the 29 questions I rejected** (79.3%). Of the 64 questions it passed, I accepted 58 (90.6%). However, filtering out every judge FAIL would also discard **63 of the 121 questions I accepted** (52.1%). I would review flagged questions by hand before removing them.

My notes illustrate three common errors. Q34 mistakes a Ragas score for a human score. Q62 lists four frame-sets where the slide lists five. Q125 interprets the slide number as a count of emails.

### Results by lecture and question type

| Lecture | Questions | Judge PASS | Human PASS |
|---|---:|---:|---:|
| `01_intro` | 5 | 40% | 60% |
| `02_intro_to LLMs_Prompt_E` | 21 | 38% | 86% |
| `04_RAG` | 40 | 45% | 95% |
| `agentic` | 21 | 38% | 81% |
| `agentic_cont` | 21 | 48% | 67% |
| `demo_NLP_Pipeline_Report_2` | 21 | 33% | 71% |
| `object detection` | 21 | 52% | 76% |

| Question type | Questions | Judge PASS | Human PASS |
|---|---:|---:|---:|
| Recall | 63 | 51% | 79% |
| Understanding | 23 | 43% | 65% |
| Application | 24 | 17% | 75% |
| Untyped (original RAG questions) | 40 | 45% | 95% |

Application questions had the largest gap. The judge accepted 4 of 24, while I accepted 18. The original 40 RAG questions had no type labels, so the report lists them separately.

## Experiences and lessons learned

- **Tools used:** Claude Code (desktop app) as the coding agent, with the [ponytail](https://github.com/dietrichgebert/ponytail) skill ("smallest complete change, no unrequested extras"). Local LLMs through Ollama. Codex helped integrate the human ratings, update the report and revise the page.
- **Key prompts:** "Csináld meg a feladatot a readme alapján, használd a ponytail skillt!" (do the assignment from the README, using the ponytail skill). For the revision, the grader's feedback was pasted in with "javítsd ki és rakd is fel githubra" (fix it and push it to GitHub). The generator and judge prompts are `GEN_PROMPT` and `JUDGE_PROMPT` in [qbank.py](qbank.py).
- **What had to be fixed:**
  - The first judge prompt was far too strict: only 5/40 PASS. Most of its FAIL reasons were about wording (for example "uses 'versatility' instead of 'versatility for complex tasks'") or about omitted minor details, which the criteria never asked for. One added line, "judge the meaning, not the wording", raised it to 18/40. This change was made **before** any hand rating existed, so the judge was not tuned on the human labels. The judge prompt was not changed for the revision.
  - The judge's reasoning sometimes contains hallucinations even when the verdict is right. On Q34 it invented a "human annotators' score of 0.78" that is not on the slide.
  - The generator makes real mistakes that the check has to catch. Q34 reads the Ragas row of a results table as "the human annotators' score".
  - Revision: two decks start with a copyright-notice slide, and the first run produced "What type of copyright laws protect this presentation?" twice. Copyright notices and reference lists are now skipped.
- **Lessons learned:**
  - The rubric is part of the measurement: one sentence in the judge prompt moved the PASS rate from 12.5% to 45%.
  - Read the judge's reasoning, not only its verdict. That is how the over-strictness and the hallucinated numbers were found.
  - A different model as judge is cheap to set up locally and avoids self-preference bias, but a small (8B) judge is noisy.
  - Raw agreement can look good just because one class dominates; Cohen's kappa corrects for chance agreement.
  - Reporting both kinds of disagreement matters. The judge missed six questions I rejected and flagged 63 that I accepted.
  - More source material brings new failure modes: boilerplate slides, slides that only pose a question, table-of-contents slides and jumbled diagram text. Looking at the first few dozen generated questions found the boilerplate problem before the full run.
  - The judge rejected 20 of the 24 application questions. These are worth inspecting separately when refining the rubric.
