# LLM-generated question bank with a quality check

AI in Practice, BME MSc 2026, homework **#16** (assignment text: [ASSIGNMENT.md](ASSIGNMENT.md)).

**519 exam questions** are generated from **all 7 lecture slide decks** of the course (369 pages; 281 content slides, about 25,700 words of slide text).
An LLM-as-judge checks each answer against its source slide. I rated all 519 questions by hand. The judge agreed with me on 278 (53.6%).

On the [live page](https://epatrik107.github.io/ai_in_practise_HW/), you can filter by lecture, question type, judge verdict and human rating. Each question shows the source slide and the judge's reasoning. Every human FAIL includes an explanation.

## Revision after feedback

The feedback on the first version called for more questions and broader coverage of the course.

| | first version | this version |
|---|---|---|
| Source material | 1 lecture (RAG), 40 slides | 7 lectures, 281 content slides |
| Words of slide text | 2,291 | 25,710 (11×) |
| Questions | 40, one per slide, one type | 519 (13×), 1–4 per slide, three types |
| Judge validated on | 20 hand-rated questions | 519 hand-rated questions across all lectures |

The original 40 RAG questions and judge verdicts are unchanged. The generator saw the existing question on each RAG slide so it could ask about a different point. The current report uses my latest ratings for the full bank, including the original questions.

## Data

| Lecture (file in `slides/`) | Topic | content slides | questions |
|---|---|---|---|
| `01_intro` | Human cognition when working with AI: dual processing, cognitive biases, working memory | 5 | 5 |
| `02_intro_to LLMs_Prompt_E` | LLM architecture and training, tokenization, attention, prompt engineering | 24 | 25 |
| `04_RAG` | Retrieval Augmented Generation: naive/advanced RAG, hybrid search, RAG triad, reranking | 46 | 50 |
| `agentic` | Agentic systems: workflows vs. agents, tools, MCP, memory, patterns, safety | 56 | 93 |
| `agentic_cont` | Agents continued: the loop on the wire, harness, MCP/A2A, security, evaluation, training | 54 | 134 |
| `demo_NLP_Pipeline_Report_2` | Corporate NLP pipeline demo on the Enron corpus: sentiment, annotation, evaluation | 44 | 151 |
| `object detection` | Object detection: IoU, precision/recall, mAP, two-stage detectors, YOLO | 52 | 61 |
| **total** | | **281** | **519** |

Slides with fewer than 20 words (titles, section dividers, image-only slides) and boilerplate slides (copyright notice, reference lists) are skipped.

## How it works

| Step | What happens | Model |
|---|---|---|
| `generate` | Slide text is extracted with `pypdf`. Each content slide gets one question per 40 words of text, at most 4, generated in one call so that they cover different points. The prompt asks for a mix of three types: **recall** (fact or definition), **understanding** (why/how), **application** (apply the idea to a short scenario). Each comes with a reference answer. | `qwen2.5:7b` |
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
- **Bootstrap interval.** The report resamples question pairs with replacement 2,000 times and takes the 2.5th and 97.5th percentiles of κ. Questions from the same slide can share errors, so this interval may understate uncertainty.

## Usage

To reproduce the results from the committed ratings, run the following commands with Python 3.10 or later. Then open [localhost:8000](http://localhost:8000).

```bash
python3 qbank.py report      # regenerates data/report.json from data/questions.json
python3 -m doctest qbank.py  # checks the kappa calculation
python3 -m http.server
```

To generate additional questions, install [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com) and put the course PDFs in `slides/`. The lecture PDFs are excluded from this repository. Each step skips completed items.

```bash
ollama pull qwen2.5:7b && ollama pull llama3.1:8b
uv run qbank.py generate
uv run qbank.py judge
uv run qbank.py rate
uv run qbank.py report
```

## Results

The judge passed **223 of 519** questions (43.0%). I passed **416 of 519** (80.2%). We agreed on **278 of 519** (53.6%), with **Cohen's κ = 0.14** (95% bootstrap interval 0.08–0.21). The [report](data/report.json) contains the full results.

| | Human PASS | Human FAIL | Total |
|---|---:|---:|---:|
| Judge PASS | 199 | 24 | 223 |
| Judge FAIL | 217 | 79 | 296 |
| **Total** | **416** | **103** | **519** |

**Most disagreements were questions the judge rejected.** It rejected 217 of the 416 questions I accepted (52.2%). Of the 223 questions it passed, I accepted 199 (89.2%). Using the judge as a filter would improve the share of acceptable questions from 80.2% to 89.2% while losing more than half of the questions I would keep.

**The judge caught 79 of my 103 FAILs** (76.7%). My notes give examples of what went wrong. Q34 attributes a Ragas score to human annotators. Q65 lists four frame-sets where the slide lists five. Q80 gives three components of the RAG Triad that the slide does not specify.

### Results by lecture and question type

| Lecture | Questions | Judge PASS | Human PASS |
|---|---:|---:|---:|
| `01_intro` | 5 | 40% | 60% |
| `02_intro_to LLMs_Prompt_E` | 25 | 32% | 88% |
| `04_RAG` | 50 | 38% | 90% |
| `agentic` | 93 | 44% | 81% |
| `agentic_cont` | 134 | 45% | 75% |
| `demo_NLP_Pipeline_Report_2` | 151 | 40% | 81% |
| `object detection` | 61 | 52% | 79% |

| Question type | Questions | Judge PASS | Human PASS |
|---|---:|---:|---:|
| Recall | 265 | 50% | 82% |
| Understanding | 93 | 44% | 77% |
| Application | 121 | 26% | 73% |
| Untyped (original RAG questions) | 40 | 45% | 95% |

Among the three generated question types, application questions had the largest gap. The judge accepted 31 of 121, while I accepted 88. The original 40 RAG questions had no type labels, so the report lists them separately.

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
  - Reviewing all 519 questions made it possible to measure the cost of filtering by judge verdict. The 217 rejected questions I would keep are the main reason to review flagged items manually.
  - More source material brings new failure modes: boilerplate slides, slides that only pose a question, table-of-contents slides and jumbled diagram text. Looking at the first few dozen generated questions found the boilerplate problem before the full run.
  - Scenario ("application") questions are the most useful for an exam and the hardest to check automatically: the small judge rejects three quarters of them.
