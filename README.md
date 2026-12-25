# Automated Assignment Evaluator

A web app that grades written student answers automatically and gives feedback.
Works fully offline, no API key needed.

## Features
- **Single mode:** teacher enters the model answer, key points and max marks; paste one student answer to get marks, grade and feedback
- **Batch mode:** paste or upload a CSV (`name,answer`) to grade a whole class, with ranking and class statistics
- Shows matched and missing key points for each student
- Flags answers that are almost identical to the model answer (possible copying)
- Download the results as a CSV file

## How the marks are calculated
| Part | Weight | Meaning |
|------|--------|---------|
| Keyword coverage | 50% | How many teacher key points the student covered (word stems are matched, so "plants" matches "plant") |
| Similarity | 35% | Cosine similarity of word counts between student and model answer (70% overlap counts as full) |
| Completeness | 15% | Answer length compared to the model answer (full credit at 60% of its length) |

Grade: A 90+, B 75+, C 60+, D 40+, F below 40. If no keywords are given, the app picks the most important words from the model answer.

## Tech Stack
Python, Flask, regular expressions, `difflib`, HTML/CSS/JavaScript (NLP done with the standard library)

## Setup
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000 and click **Load sample**.

## Project Structure
```
app.py                    Flask backend + evaluation engine
templates/index.html      Frontend
samples/sample_data.json  Sample question and answer
samples/students.csv      Sample class answers
requirements.txt
```

## Limitations and future work
Rule-based grading works best for factual short answers. Future work: semantic grading with AI models, multiple questions, teacher login.
