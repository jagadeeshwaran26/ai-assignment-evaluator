import csv
import difflib
import io
import json
import math
import os
import re
from collections import Counter

from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
BASE = os.path.dirname(__file__)

STOP = set("a an the is are was were be been of in on at to for and or but with by from as that this it its "
           "which who whom into than then so such can may will would should could also their there these "
           "those have has had do does did not no".split())


def stem(w):
    for suf in ("ing", "ed", "es", "s", "ly"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def tokens(text):
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def cosine(a, b):
    dot = sum(a[k] * b.get(k, 0) for k in a)
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def auto_keywords(model, n=8):
    """If the teacher gives no keywords, pick the most repeated meaningful words."""
    seen, counts = {}, Counter()
    for w in re.findall(r"[a-z0-9]+", model.lower()):
        if w not in STOP and len(w) > 3:
            s = stem(w)
            seen.setdefault(s, w)
            counts[s] += 1
    return [seen[s] for s, _ in counts.most_common(n)]


def grade_of(p):
    return "A" if p >= 90 else "B" if p >= 75 else "C" if p >= 60 else "D" if p >= 40 else "F"


def evaluate(model, keywords, max_marks, student):
    kws = [k.strip() for k in keywords.split(",") if k.strip()] or auto_keywords(model)
    s_tok = tokens(student)
    s_set = set(s_tok)
    matched, missing = [], []
    for k in kws:
        kt = tokens(k)
        (matched if kt and all(t in s_set for t in kt) else missing).append(k)

    kw_score = len(matched) / len(kws) if kws else 0
    cos = cosine(Counter(tokens(model)), Counter(s_tok))
    sim_score = min(1.0, cos / 0.7)            # 70% word overlap counts as full similarity
    m_len, s_len = len(model.split()), len(student.split())
    comp = min(1.0, s_len / max(1.0, 0.6 * m_len))   # full credit at 60% of model length

    pct = 0.0 if not student.strip() else 100 * (0.5 * kw_score + 0.35 * sim_score + 0.15 * comp)
    pct = round(pct, 1)
    copied = bool(student.strip()) and difflib.SequenceMatcher(None, model.lower(), student.lower()).ratio() > 0.92

    feedback = []
    if not student.strip():
        feedback.append("No answer was written.")
    else:
        if matched:
            feedback.append("Good: you covered " + ", ".join(matched) + ".")
        if missing:
            feedback.append("Missing key points: " + ", ".join(missing) + ".")
        if comp < 0.8:
            feedback.append("Your answer is short. Explain each point in more detail.")
        if sim_score < 0.4 and kw_score < 0.5:
            feedback.append("The answer seems to drift from the topic. Re-read the question.")
        if copied:
            feedback.append("Warning: this is almost identical to the model answer. Check for copying.")
        if pct >= 90:
            feedback.append("Excellent answer.")
    return {"marks": round(pct / 100 * max_marks, 1), "max_marks": max_marks, "percentage": pct,
            "grade": grade_of(pct), "keyword_score": round(kw_score * 100), "similarity": round(cos * 100),
            "completeness": round(comp * 100), "matched": matched, "missing": missing,
            "feedback": feedback, "copied": copied}


def _params(data):
    model = (data.get("model_answer") or "").strip()
    if not model:
        raise ValueError("Please enter the model answer.")
    try:
        max_marks = float(data.get("max_marks") or 10)
    except ValueError:
        raise ValueError("Max marks must be a number.")
    return model, data.get("keywords") or "", max_marks


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/sample")
def sample():
    with open(os.path.join(BASE, "samples", "sample_data.json"), encoding="utf-8") as f:
        data = json.load(f)
    with open(os.path.join(BASE, "samples", "students.csv"), encoding="utf-8") as f:
        data["csv"] = f.read()
    return jsonify(data)


@app.route("/api/evaluate", methods=["POST"])
def api_evaluate():
    data = request.get_json(force=True)
    try:
        model, kws, mx = _params(data)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify(evaluate(model, kws, mx, data.get("student_answer") or ""))


@app.route("/api/batch", methods=["POST"])
def api_batch():
    data = request.get_json(force=True)
    try:
        model, kws, mx = _params(data)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    rows = list(csv.DictReader(io.StringIO((data.get("csv") or "").strip())))
    if not rows:
        return jsonify({"error": "CSV is empty. Use columns: name,answer"}), 400
    rows = [{(k or "").strip().lower(): v for k, v in r.items()} for r in rows]
    if "name" not in rows[0] or "answer" not in rows[0]:
        return jsonify({"error": "CSV needs two columns named: name,answer"}), 400
    results = []
    for r in rows:
        res = evaluate(model, kws, mx, r.get("answer") or "")
        res["name"] = (r.get("name") or "").strip()
        results.append(res)
    results.sort(key=lambda x: -x["marks"])
    marks = [r["marks"] for r in results]
    stats = {"students": len(results), "average": round(sum(marks) / len(marks), 1),
             "highest": max(marks), "lowest": min(marks),
             "passed": sum(1 for r in results if r["percentage"] >= 40)}
    return jsonify({"results": results, "stats": stats})


if __name__ == "__main__":
    app.run(debug=True)
