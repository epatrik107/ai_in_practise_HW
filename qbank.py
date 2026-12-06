# /// script
# requires-python = ">=3.10"
# dependencies = ["pypdf"]
# ///
"""LLM-generated question bank with an LLM-as-judge quality check.

uv run qbank.py generate   # 40 questions from the lecture PDF (generator model)
uv run qbank.py judge      # judge model checks every answer against its source slide
uv run qbank.py rate       # you rate 20 random questions by hand (blind to the judge)
uv run qbank.py report     # judge vs. human agreement: confusion matrix, accuracy, Cohen's kappa
"""
import json
import random
import sys
import urllib.request
from pathlib import Path

PDF = Path("slides/04_RAG.pdf")
QUESTIONS = Path("data/questions.json")
REPORT = Path("data/report.json")
OLLAMA = "http://localhost:11434/api/chat"
GENERATOR = "qwen2.5:7b"
JUDGE = "llama3.1:8b"  # a different model than the generator, to avoid self-preference bias
N_QUESTIONS, N_RATED = 40, 20

GEN_PROMPT = """You are writing exam questions for a university course on AI in practice.
Here is the text of one lecture slide:
<<<
{source}
>>>
Write ONE short-answer exam question that tests understanding of this slide, and its correct answer in 1-3 sentences.
The answer must be fully supported by the slide text. Do not ask about slide numbers, titles or authors.
Return JSON with keys "question" and "answer"."""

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
    return json.loads(QUESTIONS.read_text())


def save(qs):
    QUESTIONS.write_text(json.dumps(qs, indent=2, ensure_ascii=False))


def generate():
    from pypdf import PdfReader
    slides = [{"page": i, "source": " ".join((p.extract_text() or "").split())}
              for i, p in enumerate(PdfReader(PDF).pages, 1)]
    # one question per slide, from the 40 slides with the most text, kept in lecture order
    slides = sorted(sorted(slides, key=lambda s: -len(s["source"].split()))[:N_QUESTIONS], key=lambda s: s["page"])
    QUESTIONS.parent.mkdir(exist_ok=True)
    qs = []
    for i, s in enumerate(slides, 1):
        out = ask(GENERATOR, GEN_PROMPT.format(**s), schema(question={"type": "string"}, answer={"type": "string"}))
        qs.append({"id": i, **s, "question": out["question"], "answer": out["answer"]})
        print(f"[{i}/{len(slides)}] slide {s['page']}: {out['question']}")
    save(qs)


def judge():
    qs = load()
    verdict = schema(reasoning={"type": "string"}, verdict={"type": "string", "enum": ["PASS", "FAIL"]})
    for q in qs:
        q["judge"] = ask(JUDGE, JUDGE_PROMPT.format(**q), verdict)
        print(f"[{q['id']}] {q['judge']['verdict']}: {q['judge']['reasoning'][:100]}")
        save(qs)


def rate():
    qs = load()
    print("Rate each question yourself (the judge's verdict is hidden).\n" + CRITERIA)
    for q in random.Random(0).sample(qs, N_RATED):
        if "human" in q:
            continue
        print(f"\n--- Q{q['id']} (slide {q['page']}) ---\nSOURCE: {q['source']}\n\nQ: {q['question']}\nA: {q['answer']}")
        while (v := input("PASS? [y/n]: ").strip().lower()) not in ("y", "n"):
            pass
        q["human"] = "PASS" if v == "y" else "FAIL"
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


def report():
    qs = load()
    rated = [q for q in qs if "human" in q]
    j, h = [q["judge"]["verdict"] for q in rated], [q["human"] for q in rated]
    r = {
        "generator": GENERATOR, "judge": JUDGE,
        "n_questions": len(qs),
        "judge_pass_rate": sum(q["judge"]["verdict"] == "PASS" for q in qs) / len(qs),
        "n_rated": len(rated),
        "human_pass_rate": h.count("PASS") / len(h),
        "agreement": sum(x == y for x, y in zip(j, h)) / len(h),
        "cohen_kappa": cohen_kappa(j, h),
        # rows: judge verdict, columns: human verdict
        "confusion": {a: {b: sum(x == a and y == b for x, y in zip(j, h)) for b in ("PASS", "FAIL")} for a in ("PASS", "FAIL")},
    }
    REPORT.write_text(json.dumps(r, indent=2))
    print(json.dumps(r, indent=2))


if __name__ == "__main__":
    {"generate": generate, "judge": judge, "rate": rate, "report": report}[sys.argv[1]]()
