# Colab Notebook Guide — TakeMeter

Step-by-step instructions for filling in and running the TakeMeter starter notebook.

---

## Before You Start

1. Open the starter notebook → **File → Save a copy in Drive**
2. Go to **Runtime → Change runtime type → T4 GPU → Save**
3. In the left sidebar, click the 🔑 icon → **Add secret**:
   - Name: `GROQ_API_KEY`
   - Value: your Groq API key
   - Enable "Notebook access"

---

## Section 1 — Label Map and Data Upload

Paste this label map exactly:

```python
LABEL_MAP = {
    "analysis": 0,
    "hot_take": 1,
    "reaction": 2,
}
```

When prompted to upload a file, upload **`data/labeled.csv`** from your repo.

The CSV must have at least these two columns:
- `text` — the post/comment text
- `label` — one of: `analysis`, `hot_take`, `reaction`

---

## Section 2 — Dataset Split and Tokenization

Run as-is. Verify the output looks reasonable:
- Train: ~70% of your examples
- Validation: ~15%
- Test: ~15%

**Download the test split** after this section runs (Files panel → `test.csv` → right-click → Download). You need it to run the baseline locally.

Check the label distribution printout. If any label is <10% of the test set, note it — your per-class metrics for that label will be unreliable.

---

## Section 3 — Fine-Tuning

Run as-is with default hyperparameters first:
- Learning rate: `2e-5`
- Epochs: `3`
- Batch size: `16`

Training takes **5–15 minutes** on a T4 GPU.

Watch the validation loss — if it starts rising after epoch 2, that's overfitting. You can set `num_train_epochs=2` and retrain.

**If you change any hyperparameter**, note:
1. What you changed
2. Why (e.g., "validation loss was rising at epoch 3")
3. What the effect was

This goes in your README under "Key hyperparameter decisions."

---

## Section 4 — Evaluation (Fine-tuned Model)

Run as-is. This generates:
- Per-class precision, recall, F1
- Confusion matrix → **`confusion_matrix.png`**
- List of wrong predictions

**Copy 3+ wrong predictions** — you'll analyze them in depth in your README. For each one, answer: which boundary was confused? Why? Is it a labeling problem or a data problem?

---

## Section 5 — Baseline (Groq Zero-Shot)

Add your Groq API key (already in Secrets — the cell should auto-read it).

Paste this classification prompt into the provided cell:

```python
LABEL_NAMES = ["analysis", "hot_take", "reaction"]

def classify_with_groq(text, client):
    prompt = f"""You are classifying r/nba (NBA basketball) posts.

ANALYSIS — structured argument with specific, verifiable evidence (stats, historical comparison, tactical breakdown). Evidence is load-bearing: removing it collapses the argument.
HOT_TAKE — bold confident opinion without genuine reasoning. Evidence, if present, is decorative: removing it leaves the opinion intact.
REACTION — immediate emotional/observational response to a specific recent event. Post loses meaning without knowing what happened.

Decision rule: if removing the stat leaves the opinion intact → hot_take. If the argument collapses → analysis. Short freestanding opinions with no event anchor → hot_take.

Classify this post. Reply with ONLY one word: analysis, hot_take, or reaction

Post: {text[:800]}"""

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        max_tokens=10,
    )
    return response.choices[0].message.content.strip().lower()
```

If more than ~10% of responses are unparseable (not one of the three label names), tighten the prompt — add "Reply with exactly one of these words: analysis, hot_take, reaction" and try again.

---

## Section 6 — Comparison and Export

Run as-is after Sections 4 and 5. This generates:
- Side-by-side accuracy comparison
- **`evaluation_results.json`**

**Download both files** and commit to your repo:
- `confusion_matrix.png`
- `evaluation_results.json`

---

## After Colab

1. Run the local baseline:
   ```bash
   python prelabel.py --mode baseline --input data/test.csv --output data/baseline_results.csv
   ```

2. Fill in the README tables (accuracy, per-class metrics, confusion matrix as markdown).

3. Paste your wrong predictions into Claude and ask: "What patterns do you see in these misclassifications? Look for label pair confusion, post length, sarcasm, or any structural similarity."

4. Verify Claude's suggested patterns against your actual examples before writing them into your README.
