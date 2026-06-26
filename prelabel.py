"""
prelabel.py — Pre-label raw posts using Groq (llama-3.3-70b-versatile).

This script serves TWO purposes:
  1. Pre-labeling: run on data/raw_posts.csv → data/prelabeled.csv
     for human review before finalizing data/labeled.csv
  2. Baseline evaluation: run on the test split after fine-tuning
     → data/baseline_results.csv for the evaluation report

Usage:
  pip install groq pandas
  export GROQ_API_KEY="your-key-here"   # or set GROQ_API_KEY in your environment

  # Pre-label all raw posts (Milestone 3):
  python prelabel.py --mode prelabel --input data/raw_posts.csv --output data/prelabeled.csv

  # Run baseline on test set (Milestone 4 / Colab export):
  python prelabel.py --mode baseline --input data/test.csv --output data/baseline_results.csv

Output columns (prelabel mode):
  all original columns + groq_label, groq_confidence, groq_raw_response

Output columns (baseline mode):
  id, text, true_label, predicted_label, confidence, correct
"""

import argparse
import csv
import os
import re
import time

from groq import Groq

# ── Label definitions (keep in sync with planning.md) ─────────────────────────

LABEL_DEFINITIONS = """
You are classifying r/nba (NBA basketball) posts into exactly one of three categories:

ANALYSIS — The post makes a structured argument backed by specific, verifiable evidence:
statistics, historical comparisons, or tactical/strategic observations. The evidence
genuinely supports the conclusion (not just decorative). A reader could evaluate the
claim by checking the evidence.

HOT_TAKE — A bold, confident opinion stated without supporting evidence, or with evidence
that is vague, cherry-picked, or decorative. The post asserts rather than argues.
Often uses hyperbolic framing ("X is overrated," "Y is the GOAT," "Z is finished")
without genuine reasoning. If removing the stat would leave the opinion intact, it's
still a HOT_TAKE.

REACTION — An immediate emotional or observational response to a specific recent event
(a game, play, trade, press conference). Little to no argument — expressing a feeling
or capturing a moment. The post would lose its meaning if you didn't know what just
happened.

Decision rules for ambiguous cases:
- Stat-backed opinion: if the stat is decorative (opinion survives without it) → HOT_TAKE
  If the stat is load-bearing (argument collapses without it) → ANALYSIS
- Emotional claim after a game: if it's expressing a feeling about the event → REACTION
  If the claim stands independently of the event → HOT_TAKE
- Short freestanding claim (no event anchor) → HOT_TAKE
""".strip()


CLASSIFICATION_PROMPT = """
{label_defs}

Classify the following post. Respond with ONLY a JSON object in this exact format:
{{"label": "<ANALYSIS|HOT_TAKE|REACTION>", "confidence": <0.0-1.0>, "reason": "<one sentence>"}}

Post:
{text}
""".strip()

VALID_LABELS = {"ANALYSIS", "HOT_TAKE", "REACTION"}

# ── Groq client ────────────────────────────────────────────────────────────────


def make_client() -> Groq:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise ValueError(
            "Set GROQ_API_KEY environment variable before running.\n"
            "  export GROQ_API_KEY='your-key-here'"
        )
    return Groq(api_key=api_key)


def classify_post(client: Groq, text: str, retries: int = 3) -> dict:
    """
    Send one post to Groq and parse the response.
    Returns: {label, confidence, raw_response, parse_error}
    """
    prompt = CLASSIFICATION_PROMPT.format(
        label_defs=LABEL_DEFINITIONS,
        text=text[:1200],
    )

    for attempt in range(retries):
        try:
            completion = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=150,
            )
            raw = completion.choices[0].message.content.strip()
            return parse_response(raw)
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
            else:
                return {"label": None, "confidence": None, "raw_response": str(e), "parse_error": True}

    return {"label": None, "confidence": None, "raw_response": "", "parse_error": True}


def parse_response(raw: str) -> dict:
    """Extract label and confidence from Groq JSON response."""
    # Try strict JSON parse first
    import json
    try:
        # Find JSON object in response (model sometimes adds prose before/after)
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            obj = json.loads(match.group())
            label = obj.get("label", "").upper().strip()
            confidence = float(obj.get("confidence", 0))
            if label in VALID_LABELS:
                return {
                    "label": label,
                    "confidence": round(confidence, 3),
                    "raw_response": raw,
                    "parse_error": False,
                }
    except Exception:
        pass

    # Fallback: look for label name anywhere in response
    for lbl in VALID_LABELS:
        if lbl in raw.upper():
            return {
                "label": lbl,
                "confidence": None,
                "raw_response": raw,
                "parse_error": False,
            }

    return {"label": None, "confidence": None, "raw_response": raw, "parse_error": True}


# ── Pre-label mode ─────────────────────────────────────────────────────────────


def run_prelabel(input_path: str, output_path: str):
    """
    Pre-label all posts in input_path and write to output_path.
    Adds columns: groq_label, groq_confidence, groq_raw_response, parse_error
    """
    client = make_client()

    with open(input_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames or []

    out_fields = fieldnames + ["groq_label", "groq_confidence", "groq_raw_response", "parse_error"]
    # Add a human label column for you to fill in during review
    out_fields = out_fields + ["label", "annotation_notes"]

    parse_errors = 0
    results = []

    print(f"Pre-labeling {len(rows)} posts...")
    for i, row in enumerate(rows):
        result = classify_post(client, row["text"])
        row["groq_label"] = result["label"] or "PARSE_ERROR"
        row["groq_confidence"] = result["confidence"] or ""
        row["groq_raw_response"] = result["raw_response"][:300]
        row["parse_error"] = result["parse_error"]
        # Leave label blank for human to fill — default to groq suggestion
        row["label"] = row["groq_label"].lower() if result["label"] else ""
        row["annotation_notes"] = ""
        results.append(row)

        if result["parse_error"]:
            parse_errors += 1

        if (i + 1) % 10 == 0:
            print(f"  {i + 1}/{len(rows)} done ({parse_errors} parse errors so far)")

        # Polite rate limiting — Groq free tier: ~30 req/min
        time.sleep(2.1)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=out_fields)
        writer.writeheader()
        writer.writerows(results)

    print(f"\nPre-labeled {len(results)} posts -> {output_path}")
    print(f"  Parse errors: {parse_errors} ({100*parse_errors/max(len(results),1):.1f}%)")
    print("\nNext step:")
    print("  Open data/prelabeled.csv in Excel or Google Sheets.")
    print("  Review EVERY row. Change 'label' column where Groq is wrong.")
    print("  Add 'annotation_notes' for difficult cases (used in your README).")
    print("  Save the final reviewed file as data/labeled.csv")


# ── Baseline evaluation mode ───────────────────────────────────────────────────


def run_baseline(input_path: str, output_path: str):
    """
    Run zero-shot classification on a test CSV (must have 'text' and 'label' columns).
    Writes predictions + correctness to output_path.
    Prints accuracy and per-class metrics.
    """
    client = make_client()

    with open(input_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if "label" not in (rows[0] if rows else {}):
        raise ValueError("Input CSV must have a 'label' column with true labels.")

    results = []
    correct = 0
    parse_errors = 0

    # For per-class metrics
    from collections import defaultdict
    tp = defaultdict(int)
    fp = defaultdict(int)
    fn = defaultdict(int)

    print(f"Running baseline on {len(rows)} test examples...")
    for i, row in enumerate(rows):
        true_label = row["label"].upper().replace("-", "_")
        result = classify_post(client, row["text"])
        pred_label = result["label"] or "UNKNOWN"

        is_correct = pred_label == true_label
        if is_correct:
            correct += 1
            tp[true_label] += 1
        else:
            fn[true_label] += 1
            fp[pred_label] += 1

        if result["parse_error"]:
            parse_errors += 1

        results.append({
            "id": row.get("id", i),
            "text": row["text"][:200],
            "true_label": true_label,
            "predicted_label": pred_label,
            "confidence": result["confidence"] or "",
            "correct": is_correct,
            "raw_response": result["raw_response"][:200],
        })

        if (i + 1) % 10 == 0:
            print(f"  {i + 1}/{len(rows)} done")

        time.sleep(2.1)

    # Write results
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    # Print summary
    n = len(rows)
    accuracy = correct / n if n else 0
    print(f"\n{'='*50}")
    print(f"BASELINE RESULTS ({n} test examples)")
    print(f"{'='*50}")
    print(f"Overall accuracy: {accuracy:.3f} ({correct}/{n})")
    print(f"Parse errors: {parse_errors}")
    print()

    all_labels = sorted(set(list(tp.keys()) + list(fn.keys())))
    print(f"{'Label':<15} {'Precision':>10} {'Recall':>10} {'F1':>10}")
    print("-" * 50)
    macro_f1 = 0
    for lbl in all_labels:
        prec = tp[lbl] / (tp[lbl] + fp[lbl]) if (tp[lbl] + fp[lbl]) > 0 else 0
        rec = tp[lbl] / (tp[lbl] + fn[lbl]) if (tp[lbl] + fn[lbl]) > 0 else 0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0
        macro_f1 += f1
        print(f"{lbl:<15} {prec:>10.3f} {rec:>10.3f} {f1:>10.3f}")

    macro_f1 /= len(all_labels) if all_labels else 1
    print("-" * 50)
    print(f"{'Macro F1':<15} {macro_f1:>31.3f}")
    print(f"\nFull results saved to {output_path}")


# ── CLI ────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TakeMeter — Groq pre-labeling and baseline evaluation")
    parser.add_argument("--mode", choices=["prelabel", "baseline"], required=True,
                        help="prelabel: annotate raw data | baseline: evaluate test set")
    parser.add_argument("--input", required=True, help="Input CSV path")
    parser.add_argument("--output", required=True, help="Output CSV path")
    args = parser.parse_args()

    if args.mode == "prelabel":
        run_prelabel(args.input, args.output)
    else:
        run_baseline(args.input, args.output)
