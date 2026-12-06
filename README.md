# LLM-generated question bank with a quality check

AI in Practice, BME MSc 2026, homework **#16** (assignment text: [ASSIGNMENT.md](ASSIGNMENT.md)).

40 exam questions are generated from one lecture (**Retrieval Augmented Generation**, `04_RAG.pdf`).
An LLM-as-judge checks each answer against its source slide. I rated 20 questions by hand and measured how well the judge agrees with me.

**Live page:** [RAG Question Bank](https://epatrik107.github.io/ai_in_practise_HW/)

## How it works

| Step | What happens | Model |
|---|---|---|
| `generate` | Slide text is extracted with `pypdf`. The 40 slides with the most text each get one short-answer question plus a reference answer. | `qwen2.5:7b` |
| `judge` | For each question the judge sees the source slide, the question and the answer. It returns a short reasoning, then `PASS` or `FAIL`. | `llama3.1:8b` |
| `rate` | 20 randomly chosen questions (fixed seed) are rated with the same criteria; the tool hides the judge's verdict. | human |
| `report` | Judge vs. human: confusion matrix, raw agreement, Cohen's kappa. | — |

**PASS criteria** (identical for judge and human):
1. the question is clear and can be answered from the source slide alone;
2. the answer is correct and every claim in it is supported by the slide.

Design choices worth defending:
- **The judge is a different model than the generator.** An LLM tends to rate its own output favourably (self-preference bias).
- **The judge reasons before giving its verdict.** The JSON schema puts `reasoning` before `verdict`, so the verdict is conditioned on the explanation.
- **Temperature 0 and a fixed seed**, so reruns give the same output.
- **The rating tool is blind**: it hides the judge's verdict, so the rater is not anchored by it.
- **Cohen's kappa instead of raw agreement only.** If most questions pass, a judge that always says PASS still gets high raw agreement. Kappa removes the agreement expected by chance: κ = (p_o − p_e) / (1 − p_e), where p_o is the observed agreement and p_e the agreement expected from each rater's PASS/FAIL rates.

## Usage

Requirements: [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com) with both models pulled. Put the lecture PDF at `slides/04_RAG.pdf`; the slides are course material and are not in this repo.

```bash
ollama pull qwen2.5:7b && ollama pull llama3.1:8b
uv run qbank.py generate   # -> data/questions.json
uv run qbank.py judge      # adds "judge" to every question
uv run qbank.py rate       # interactive, adds "human" to 20 questions
uv run qbank.py report     # -> data/report.json
python3 -m doctest qbank.py   # self-check of the kappa function
python3 -m http.server     # view index.html at http://localhost:8000
```

The page `index.html` only reads `data/*.json`, so GitHub Pages serves it directly from the repository root.

## Results

| | |
|---|---|
| Questions generated | 40 (one per slide) |
| Judge PASS, first prompt | 5 / 40 (12.5%) |
| Judge PASS, final prompt | 18 / 40 (45%) |
| Hand-rated sample | 20 (random, seed 0) |
| Human PASS rate | 18 / 20 (90%) |
| Judge–human agreement | 8 / 20 (40%) |
| Cohen's kappa | −0.03 |

| | human PASS | human FAIL |
|---|---|---|
| **judge PASS** | 7 | 1 (Q26) |
| **judge FAIL** | 11 | 1 (Q34) |

**Interpretation:** on this sample the judge does no better than chance (κ ≈ 0). Its errors are mostly false FAILs: it rejected 11 of the 18 questions I accepted, typically for small wording differences or for omitted details. Of the 2 bad questions it caught Q34 (misread results table) and missed Q26 (turns "ranked 100th" into "ranked last" and adds an unsupported explanation). As a filter it would throw away good questions rather than let bad ones through.

With n = 20, and only 2 FAILs in the human rating, kappa is very unstable: treat it as a sanity check, not a precise measurement. All numbers are also in `data/report.json` and on the live page.

**Second rater:** Claude Opus 5.5 (the coding agent) also rated the same 20 questions, and its labels match mine on all 20 (FAIL only Q26 and Q34). A strong LLM can therefore match a human on this task, while the small local judge cannot.

## Experiences and lessons learned

- **Tools used:** Claude Code (desktop app) as the coding agent, with the [ponytail](https://github.com/dietrichgebert/ponytail) skill ("smallest complete change, no unrequested extras"). Local LLMs through Ollama.
- **Key prompts:** "Csináld meg a feladatot a readme alapján, használd a ponytail skillt!" (do the assignment from the README, using the ponytail skill). The generator and judge prompts are `GEN_PROMPT` and `JUDGE_PROMPT` in [qbank.py](qbank.py).
- **What had to be fixed:**
  - The first judge prompt was far too strict: only 5/40 PASS. Most of its FAIL reasons were about wording (for example "uses 'versatility' instead of 'versatility for complex tasks'") or about omitted minor details, which the criteria never asked for. One added line, "judge the meaning, not the wording", raised it to 18/40. This change was made **before** any hand rating existed, so the judge was not tuned on the human labels.
  - The judge's reasoning sometimes contains hallucinations even when the verdict is right. On Q34 it invented a "human annotators' score of 0.78" that is not on the slide.
  - The generator makes real mistakes that the check has to catch. Q34 reads the Ragas row of a results table as "the human annotators' score".
- **Lessons learned:**
  - The rubric is part of the measurement: one sentence in the judge prompt moved the PASS rate from 12.5% to 45%.
  - Read the judge's reasoning, not only its verdict. That is how the over-strictness and the hallucinated numbers were found.
  - A different model as judge is cheap to set up locally and avoids self-preference bias, but a small (8B) judge is noisy.
  - Raw agreement can look good just because one class dominates; Cohen's kappa corrects for chance agreement.
  - Even after the prompt fix, the 8B judge agrees with the human rating only at chance level. A judge has to be validated against independent ratings before its verdicts are trusted.
