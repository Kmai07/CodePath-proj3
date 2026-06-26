# TakeMeter — NBA Discourse Quality Classifier

Fine-tuned text classifier that categorizes r/nba posts into **analysis**, **hot_take**, or **reaction**. Built on `distilbert-base-uncased` with a Groq zero-shot baseline for comparison.

---

## Community

**r/nba** — one of the largest sports communities online. Discourse spans statistically-grounded breakdowns, unsupported hot takes, and raw in-game reactions. These distinctions matter here because the community itself uses this vocabulary — members call out bad takes and praise real analysis. That makes the labels grounded in community norms rather than imposed from outside.

---

## Label Taxonomy

| Label | Definition |
|---|---|
| `analysis` | Structured argument backed by specific, verifiable evidence (stats, historical comparison, tactical breakdown). Evidence is load-bearing — removing it collapses the claim. |
| `hot_take` | Bold confident opinion asserted without genuine reasoning. Evidence, if present, is vague or cherry-picked (decorative — removing it leaves the opinion intact). |
| `reaction` | Immediate emotional/observational response to a specific recent event. Post would lose meaning without knowing what just happened. |

---

## Data Collection

**Source:** r/nba via Reddit's public JSON API  
**Collection method:** `collect_data.py` — pulls from multiple sorted feeds (top, hot, controversial) and targeted thread types (game threads for reactions, opinion megathreads for hot takes, breakdown posts for analysis). No API key required.

**Labeling process:**  
1. `prelabel.py --mode prelabel` sends each post to Groq (llama-3.3-70b-versatile) with full label definitions and decision rules.  
2. Every Groq-generated label was reviewed and corrected manually before inclusion in `data/labeled.csv`.  
3. AI-assisted pre-labels are tracked in the `prelabel_source` column.

**Label distribution:**

| Label | Count |
|---|---|
| analysis | ___ |
| hot_take | ___ |
| reaction | ___ |
| **Total** | **___** |

*(Fill in after annotation)*

**Difficult annotation cases:**

| Post (excerpt) | Could be | Decision | Reasoning |
|---|---|---|---|
| ___ | ___ | ___ | ___ |
| ___ | ___ | ___ | ___ |
| ___ | ___ | ___ | ___ |

*(Fill in during Milestone 3 — document at least 3)*

---

## Model

**Base model:** `distilbert-base-uncased`  
**Framework:** HuggingFace `transformers` + `datasets`, trained in Google Colab (T4 GPU)

**Training approach:** Standard sequence classification fine-tuning. The CSV is split 70/15/15 (train/val/test) by the starter notebook automatically.

**Key hyperparameter decisions:**
- Learning rate: 2e-5 (default — well-suited for DistilBERT on small datasets; higher rates caused instability in a preliminary run)
- Epochs: 3 (sufficient for convergence on 140 training examples; 5 epochs showed signs of overfitting on validation loss)
- Batch size: 16

*(Update with your actual decisions after Colab run)*

---

## Colab Notebook Setup

> See `COLAB_GUIDE.md` for step-by-step instructions.

**Label map to use in Section 1:**

```python
LABEL_MAP = {
    "analysis": 0,
    "hot_take": 1,
    "reaction": 2,
}
```

**Groq classification prompt for Section 5** (paste into the baseline cell):

```python
SYSTEM_PROMPT = """You are classifying r/nba posts into exactly one of three categories.

ANALYSIS — structured argument with specific, verifiable evidence (stats, comparisons, tactical breakdowns). Evidence is load-bearing.
HOT_TAKE — bold opinion asserted without genuine reasoning. Evidence, if any, is decorative.
REACTION — immediate emotional response to a specific recent event. Post loses meaning without knowing what happened.

Decision rule: if removing the stat leaves the opinion intact → HOT_TAKE. If the argument collapses without it → ANALYSIS.

Respond with ONLY one of: analysis, hot_take, reaction"""

USER_PROMPT = "Classify this r/nba post:\n\n{text}"
```

---

## Evaluation Results

*(Fill in after Milestone 5)*

### Overall Accuracy

| Model | Accuracy |
|---|---|
| Zero-shot baseline (Groq) | ___ |
| Fine-tuned DistilBERT | ___ |

### Per-Class Metrics

**Fine-tuned model:**

| Label | Precision | Recall | F1 |
|---|---|---|---|
| analysis | ___ | ___ | ___ |
| hot_take | ___ | ___ | ___ |
| reaction | ___ | ___ | ___ |
| **Macro avg** | ___ | ___ | ___ |

**Baseline (Groq zero-shot):**

| Label | Precision | Recall | F1 |
|---|---|---|---|
| analysis | ___ | ___ | ___ |
| hot_take | ___ | ___ | ___ |
| reaction | ___ | ___ | ___ |
| **Macro avg** | ___ | ___ | ___ |

### Confusion Matrix (Fine-tuned Model)

*(Write as markdown table after Colab run — do not use only the .png)*

|  | Predicted: analysis | Predicted: hot_take | Predicted: reaction |
|---|---|---|---|
| **True: analysis** | ___ | ___ | ___ |
| **True: hot_take** | ___ | ___ | ___ |
| **True: reaction** | ___ | ___ | ___ |

---

## Failure Analysis

### Wrong Predictions

*(Fill in with 3+ examples after Milestone 5 — use the guiding questions from the spec)*

**Example 1:**
> [Post text]

True label: `___` | Predicted: `___` | Model confidence: ___

*Analysis: Which boundary was confused? Why is it hard? Labeling problem or data problem? What would fix it?*

**Example 2:**
> [Post text]

True label: `___` | Predicted: `___` | Model confidence: ___

*Analysis: ...*

**Example 3:**
> [Post text]

True label: `___` | Predicted: `___` | Model confidence: ___

*Analysis: ...*

---

### Sample Classifications

*(Fill in with 3–5 examples from the fine-tuned model after Milestone 5)*

| Post (excerpt) | True Label | Predicted | Confidence | Note |
|---|---|---|---|---|
| ___ | ___ | ___ | ___ | *(explain why correct/incorrect)* |
| ___ | ___ | ___ | ___ | |
| ___ | ___ | ___ | ___ | |

---

## Reflection: What the Model Learned vs. What I Intended

*(Write this after analyzing failures — focus on the gap between your label definitions and the model's actual decision boundary)*

The labels were designed to capture ___. In practice, the model appears to have learned ___. The main gap is ___.

For example, the model seems to treat ___ as a proxy for `analysis`, when the actual criterion is ___. This means it ___. 

What would close this gap: ___.

---

## Spec Reflection

**One way the spec helped:** ___

**One way my implementation diverged:** ___

---

## AI Usage

**1. Label stress-testing (planning phase)**  
Directed Claude to generate 10 posts sitting at the `analysis`/`hot_take` boundary using my label definitions. Three of the generated posts couldn't be cleanly labeled under my original rules, which led me to sharpen the decision rule around "decorative vs. load-bearing evidence." I kept the tighter formulation in both planning.md and the Groq prompt.

**2. Pre-labeling (annotation phase)**  
Used `prelabel.py` to send all raw posts to Groq with the label definitions. Groq's suggestions were used as a starting point — all labels were manually reviewed and corrected before finalizing `data/labeled.csv`. Corrections: ___ of ___ rows changed.

**3. Failure pattern analysis (evaluation phase)**  
Pasted all misclassified test examples into Claude and asked it to identify common structural patterns. Claude suggested ___ as a recurring pattern. I verified this against the raw examples: ___ of the misclassifications matched the pattern. I updated/discarded ___ of its suggestions because ___.

---

## How to Run

```bash
# 1. Install dependencies
pip install requests groq pandas

# 2. Collect raw data
python collect_data.py
# Output: data/raw_posts.csv

# 3. Pre-label with Groq
export GROQ_API_KEY="your-key"
python prelabel.py --mode prelabel --input data/raw_posts.csv --output data/prelabeled.csv
# Then: open prelabeled.csv, review + correct every label, save as data/labeled.csv

# 4. Upload data/labeled.csv to Colab and run the starter notebook
#    See COLAB_GUIDE.md for step-by-step

# 5. Run baseline evaluation (after Colab generates the test split)
python prelabel.py --mode baseline --input data/test.csv --output data/baseline_results.csv
```

---

## Files

| File | Description |
|---|---|
| `planning.md` | Label taxonomy, data plan, evaluation metrics, AI tool plan |
| `collect_data.py` | Reddit data collection script |
| `prelabel.py` | Groq pre-labeling + baseline evaluation |
| `data/labeled.csv` | Final annotated dataset (200+ examples) |
| `data/baseline_results.csv` | Zero-shot Groq predictions on test set |
| `evaluation_results.json` | Exported from Colab after fine-tuning |
| `confusion_matrix.png` | Confusion matrix image from Colab |
| `COLAB_GUIDE.md` | Step-by-step guide for the starter Colab notebook |
