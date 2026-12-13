# /// script
# requires-python = ">=3.10"
# dependencies = ["pypdf"]
# ///
"""LLM-generated question bank with an LLM-as-judge quality check.

uv run qbank.py generate   # questions from every lecture PDF in slides/ (generator model)
uv run qbank.py judge      # judge model checks every answer against its source slide
uv run qbank.py rate       # rate remaining questions by hand (judge verdicts hidden)
uv run qbank.py report     # judge vs. human: confusion matrix, agreement, Cohen's kappa

Every step is resumable: it only does the work that is missing from data/questions.json.
"""
import json
import random
import sys
import urllib.request
from pathlib import Path

SLIDES = Path("slides")
QUESTIONS = Path("data/questions.json")
REPORT = Path("data/report.json")
OLLAMA = "http://localhost:11434/api/chat"
GENERATOR = "qwen2.5:7b"
JUDGE = "llama3.1:8b"  # a different model than the generator, to avoid self-preference bias
MIN_WORDS, WORDS_PER_Q, MAX_PER_SLIDE = 20, 40, 4  # slides under 20 words (titles, dividers) are skipped
SKIP = ("Copyright Notice", "References", "Recommended literature")  # boilerplate and reading lists, not lecture content
TYPES = ["recall", "understanding", "application"]

GEN_PROMPT = """You are writing exam questions for a university course on AI in practice.
Here is the text of one lecture slide from the lecture "{deck}":
<<<
{source}
>>>
Write {n} short-answer exam question(s) that test understanding of this slide, each with its correct answer in 1-3 sentences.
Each question must be about a different point of the slide. Where the slide allows it, mix these question types:
"recall" (a fact or definition), "understanding" (why or how something works), "application" (apply an idea from the slide to a short scenario).
{existing}Every answer must be fully supported by the slide text. Do not ask about slide numbers, titles or authors.
Return JSON with key "questions": a list of objects with keys "type", "question" and "answer"."""

CRITERIA = """Verdict PASS only if both hold:
1. the question is clear and can be answered from the SOURCE alone;
2. the answer is correct and every claim in it is supported by the SOURCE.
Rewording the SOURCE is fine, and so is leaving out minor details: judge the meaning, not the wording.
Otherwise FAIL."""

JUDGE_PROMPT = """You are a strict grader checking an exam question bank.
SOURCE (lecture slide text):
<<<
{source}
>>>
QUESTION: {question}
PROPOSED ANSWER: {answer}

""" + CRITERIA + """ First explain briefly, then give the verdict.
Return JSON with keys "reasoning" and "verdict" ("PASS" or "FAIL")."""


def schema(**props):
    return {"type": "object", "properties": props, "required": list(props)}


def ask(model, prompt, fmt):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "format": fmt,
            "stream": False, "options": {"temperature": 0, "seed": 42}}
    req = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(json.loads(r.read())["message"]["content"])


def load():
    return json.loads(QUESTIONS.read_text()) if QUESTIONS.exists() else []


def save(qs):
    QUESTIONS.parent.mkdir(exist_ok=True)
    QUESTIONS.write_text(json.dumps(qs, indent=2, ensure_ascii=False))


def slides():
    """Every slide with enough text, and how many questions it should get (1 per 40 words, at most 4)."""
    from pypdf import PdfReader
    for pdf in sorted(SLIDES.glob("*.pdf")):
        for page, p in enumerate(PdfReader(pdf).pages, 1):
            source = " ".join((p.extract_text() or "").split())
            words = len(source.split())
            if words >= MIN_WORDS and not source.startswith(SKIP):
                yield {"deck": pdf.stem, "page": page, "source": source}, min(MAX_PER_SLIDE, max(1, words // WORDS_PER_Q))


def generate():
    qs = load()
    item = schema(type={"type": "string", "enum": TYPES}, question={"type": "string"}, answer={"type": "string"})
    for s, k in slides():
        have = [q["question"] for q in qs if (q["deck"], q["page"]) == (s["deck"], s["page"])]
        if (n := k - len(have)) <= 0:
            continue
        # questions already in the bank for this slide are shown, so new ones cover other points
        existing = "".join(f"- {h}\n" for h in have)
        existing = f"These questions are already in the bank for this slide, do not repeat them:\n{existing}" if have else ""
        fmt = schema(questions={"type": "array", "items": item, "minItems": n, "maxItems": n})
        out = ask(GENERATOR, GEN_PROMPT.format(n=n, existing=existing, **s), fmt)["questions"][:n]
        for o in out:
            qs.append({"id": len(qs) + 1, **s, "type": o["type"], "question": o["question"], "answer": o["answer"]})
            print(f"[{len(qs)}] {s['deck']} p{s['page']} {o['type']}: {o['question']}", flush=True)
        save(qs)


def judge():
    qs = load()
    verdict = schema(reasoning={"type": "string"}, verdict={"type": "string", "enum": ["PASS", "FAIL"]})
    for q in qs:
        if "judge" in q:
            continue
        q["judge"] = ask(JUDGE, JUDGE_PROMPT.format(**q), verdict)
        print(f"[{q['id']}] {q['judge']['verdict']}: {q['judge']['reasoning'][:100]}", flush=True)
        save(qs)


def rate():
    qs = load()
    todo = [q for q in qs if "human" not in q]
    print(f"{len(todo)} questions left to rate (the judge's verdict is hidden).\n" + CRITERIA)
    for q in todo:
        print(f"\n--- Q{q['id']} ({q['deck']}, slide {q['page']}) ---\nSOURCE: {q['source']}\n\nQ: {q['question']}\nA: {q['answer']}")
        while (v := input("PASS? [y/n]: ").strip().lower()) not in ("y", "n"):
            pass
        q["human"] = "PASS" if v == "y" else "FAIL"
        q["human_reason"] = input("Reason for FAIL: ").strip() if v == "n" else ""
        save(qs)  # after every answer, so quitting midway loses nothing


def cohen_kappa(a, b):
    """Agreement between two raters beyond what chance would give.

    >>> cohen_kappa("PPFF", "PPFF")
    1.0
    >>> cohen_kappa("PPPF", "PPFF")
    0.5
    >>> cohen_kappa("PPPP", "PPFF")  # a judge that always says PASS agrees only by chance
    0.0
    """
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum(a.count(c) / n * b.count(c) / n for c in set(a) | set(b))
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def kappa_ci(a, b, reps=2000):
    """95% bootstrap confidence interval of Cohen's kappa: resample the rated questions with replacement."""
    rng, n = random.Random(0), len(a)
    ks = []
    for _ in range(reps):
        idx = [rng.randrange(n) for _ in range(n)]
        k = cohen_kappa([a[i] for i in idx], [b[i] for i in idx])
        if k == k:  # skip resamples where kappa is undefined (one rater uses one label only)
            ks.append(k)
    ks.sort()
    return [ks[int(0.025 * len(ks))], ks[int(0.975 * len(ks)) - 1]]


def compare(qs):
    pairs = [(q["judge"]["verdict"], q["human"]) for q in qs if "human" in q]
    a, b = [x for x, _ in pairs], [y for _, y in pairs]
    return {
        "n": len(pairs),
        "agreement": sum(x == y for x, y in pairs) / len(pairs),
        "cohen_kappa": cohen_kappa(a, b),
        "kappa_95ci": kappa_ci(a, b),
        # rows: judge, columns: human
        "confusion": {x: {y: pairs.count((x, y)) for y in ("PASS", "FAIL")} for x in ("PASS", "FAIL")},
    }


def report():
    qs = load()
    if not any("human" in q for q in qs):
        sys.exit("Run the rate step before generating a report.")

    def pass_rate(group):
        rated = [q["human"] for q in group if "human" in q]
        return {"n": len(group), "judge_pass_rate": sum(q["judge"]["verdict"] == "PASS" for q in group) / len(group),
                "n_human": len(rated), "human_pass_rate": rated.count("PASS") / len(rated) if rated else None}

    def by(key):
        return {v: pass_rate([q for q in qs if q.get(key, "untyped") == v])
                for v in sorted({q.get(key, "untyped") for q in qs})}

    slides_used = {(q["deck"], q["page"]): q["source"] for q in qs}
    totals = pass_rate(qs)
    r = {
        "generator": GENERATOR, "judge": JUDGE, "rater": "human",
        "n_decks": len({d for d, _ in slides_used}),
        "n_slides": len(slides_used),
        "n_words": sum(len(s.split()) for s in slides_used.values()),
        "n_questions": len(qs),
        "judge_pass_rate": totals["judge_pass_rate"],
        "n_human": totals["n_human"],
        "human_pass_rate": totals["human_pass_rate"],
        "by_deck": by("deck"),
        "by_type": by("type"),
        "judge_vs_human": compare(qs),
    }
    REPORT.write_text(json.dumps(r, indent=2))
    print(json.dumps(r, indent=2))


if __name__ == "__main__":
    {"generate": generate, "judge": judge, "rate": rate, "report": report}[sys.argv[1]]()
