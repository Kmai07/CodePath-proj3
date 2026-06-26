# TakeMeter – Planning Document
**Community:** r/nba  
**Project:** Fine-tuned discourse quality classifier

---

## 1. Community

**r/nba** is one of the largest sports discussion communities on Reddit (~6 million members), producing hundreds of posts and thousands of comments daily. NBA discourse is a strong fit for this task because:

- Posts span a wide quality range in a consistent domain — the same topic (an NBA game or player) can generate a stat-backed breakdown, a one-liner hot take, and a pure emotional reaction, often within the same thread.
- The community has strong informal norms around discourse quality: posters frequently call out takes as "hot takes" or praise posts as "actually good analysis." This means my labels map onto distinctions participants themselves already make.
- Text is the primary medium — image macros and video clips exist but most discourse is written, giving clean text inputs for a classifier.

---

## 2. Label Taxonomy

Three labels, mutually exclusive and exhaustive for at least 90% of r/nba posts.

---

### `analysis`

**Definition:** The post makes a structured argument backed by specific, verifiable evidence — statistics, historical comparisons, or tactical/strategic observation. The evidence genuinely supports the conclusion rather than just decorating it. The reader could evaluate the claim by checking the evidence.

**Clear examples:**

> "Jokić this playoffs: 29.4 pts, 13.1 reb, 9.0 ast on 58% TS. For context, LeBron's best playoff run (2018) was 34/9/9 on 63% TS. Jokić is in that tier historically — the difference is supporting cast depth."

→ **analysis** — cites multiple specific stats, makes a direct comparison, and the argument stands on those numbers.

> "The Thunder are the best defensive team in the playoffs because of their switching scheme: they rank 1st in opponent 3P% (29.8%) and 2nd in paint points allowed. Their drop coverage on pick-and-roll is specifically what neutralizes guards who need to get into the paint before kicking."

→ **analysis** — tactical observation + specific stats + causal reasoning.

---

### `hot_take`

**Definition:** A bold, confident opinion stated without supporting evidence, or with evidence that is vague, cherry-picked, or decorative. The post asserts rather than argues. Strong opinion framing ("X is overrated," "Y is the GOAT," "Z is finished") without genuine reasoning.

**Clear examples:**

> "LeBron is the most overrated player in NBA history. MJ won every Finals he went to. LeBron's legacy is just media hype."

→ **hot_take** — strong claim, the "evidence" (Jordan's Finals record) is presented without context and isn't used to reason; the conclusion doesn't follow from it.

> "Steph Curry would not have won any championships without Draymond Green. Zero. Draymond is the actual reason those teams won."

→ **hot_take** — confident causal claim with no support, framed as a declarative fact.

---

### `reaction`

**Definition:** An immediate emotional or observational response to a specific recent event (a game, play, trade, press conference). Little to no argument — the post expresses a feeling or captures a moment. Often short. The post would lose its meaning if you didn't know what just happened.

**Clear examples:**

> "THAT DUNK BY WEMBY OH MY GOD"

→ **reaction** — pure in-the-moment emotional response to a specific play.

> "Can't believe the Lakers just blew a 20-point lead in the 4th. Same old Lakers. Brutal to watch."

→ **reaction** — emotional response to a game outcome, no argument, heavily event-dependent.

---

## 3. Hard Edge Cases

### Primary edge case: stat-supported hot take

**Example:**
> "LeBron is overrated — his playoff win rate against top-seeded opponents is below .500."

This post cites a stat, which sounds like `analysis`, but the framing is accusatory and the single stat is selected for effect, not used as part of a structured argument.

**Decision rule:** If removing the stat would leave a coherent, complete opinion, the stat is decorative → **hot_take**. If removing the stat would make the claim unverifiable or collapse the argument, the stat is load-bearing → **analysis**. A single cherry-picked number with no context or comparison is decorative.

### Secondary edge case: emotional reaction + mild opinion

**Example:**
> "That game was embarrassing. The Celtics have no heart when it matters."

This expresses emotion (reaction) but also makes a character claim (hot_take territory).

**Decision rule:** If the post is primarily expressing a feeling about a specific recent event and the opinion is a consequence of that feeling rather than a freestanding claim, label **reaction**. If the opinion would stand without referencing the event, label **hot_take**.

### Third edge case: short posts with no context

**Example:**
> "Tatum is a fraud."

No event reference, no stats, but also very short.

**Decision rule:** Short freestanding opinion claims with no event anchor → **hot_take**. Short posts that reference a specific recent moment ("after that game") → **reaction**.

---

## 4. Data Collection Plan

**Source:** r/nba via Reddit's public JSON API (`reddit.com/r/nba/{sort}.json`)  
Specifically: top posts from the last year, hot posts (current), and comments from game threads.

**Target distribution:** ~75 examples per label (225 total), aiming for balance.

- `analysis`: Post bodies from discussion threads, AMA responses, breakdowns. Look in megathreads and "Discussion" flaired posts.
- `hot_take`: Top-level comments in general discussion, "Unpopular Opinion" posts, player comparison threads.
- `reaction`: Game thread comments, postgame threads, trade deadline threads.

**If a label is underrepresented:** Specifically query threads where that type is likely. For `analysis`, search "breakdown" or "deep dive" posts. For `reaction`, pull from game thread comments. For `hot_take`, pull from "Unpopular opinion" megathreads.

**Collection tool:** `collect_data.py` — pulls via public JSON, saves raw text to `data/raw_posts.csv`. Pre-labeling via `prelabel.py` using Groq, with mandatory human review of every label.

**Disclosure:** Groq-generated pre-labels will be tracked in the `prelabel_source` column. All labels in the final CSV reflect human-reviewed assignments.

---

## 5. Evaluation Metrics

**Primary metrics:**

- **Per-class F1** — the most important metric because our labels are balanced but the task is subjective. F1 shows whether the model handles each class, not just the majority.
- **Macro-averaged F1** — single summary number that weights all three classes equally, appropriate for a balanced dataset.
- **Confusion matrix** — reveals *which specific boundary* the model fails on (e.g., hot_take vs. analysis), which is more actionable than accuracy alone.

**Why not accuracy alone:** Accuracy is acceptable for balanced datasets, but a model predicting only `hot_take` on a 40/30/30 split would get 40% accuracy — misleadingly close to a real model. Per-class F1 exposes this.

**Why not only precision or recall:** Both matter here. Missing real `analysis` posts (low recall) and miscategorizing `hot_take` as `analysis` (low precision) are both problems for a community moderation tool.

**Baseline comparison:** Same metrics on the Groq zero-shot baseline. The comparison tells us whether fine-tuning added value.

---

## 6. Definition of Success

**Threshold for "useful":**  
- Macro F1 ≥ 0.65 on the fine-tuned model (vs. expected baseline of ~0.40–0.55 for a hard subjective task)  
- No single class F1 below 0.50 (a class the model can't handle at all makes the tool unusable for that label)  
- Fine-tuned model outperforms zero-shot baseline by at least 10 percentage points in macro F1  

**Real-world bar:** A macro F1 of 0.65+ would be sufficient for a "soft" moderation assistant — surfacing posts for human review rather than making automated decisions. For fully automated labeling, 0.80+ would be needed.

---

## 7. AI Tool Plan

### Label stress-testing
I will give Claude my three label definitions and the two edge case descriptions, and ask it to generate 10 posts that sit at the boundary between `analysis` and `hot_take`. If any generated posts can't be labeled cleanly with my current rules, I'll tighten the definition before annotating 200 examples. This runs before data collection.

### Annotation assistance
I will use Groq (llama-3.3-70b-versatile) to pre-label all raw examples before human review. The pre-labels are stored in `prelabel_source` column and treated as suggestions only — every label in the final CSV is human-verified. This is disclosed in the README.

### Failure analysis
After fine-tuning, I will paste all misclassified test examples into Claude and ask it to identify: (1) common structural patterns in the mistakes, (2) whether errors cluster around a specific label boundary, and (3) whether short posts are disproportionately misclassified. I will then verify each suggested pattern against the actual data before including it in the evaluation report.

---

## 8. Hard Annotation Decisions (populated during Milestone 3)

*To be filled in during annotation — document at least 3 difficult cases.*

| Post (excerpt) | Could be | Decision | Reasoning |
|---|---|---|---|
| TBD | TBD | TBD | TBD |
| TBD | TBD | TBD | TBD |
| TBD | TBD | TBD | TBD |

---

## 9. Stretch Features (update before starting)

- [ ] Inter-annotator reliability
- [ ] Confidence calibration
- [ ] Error pattern analysis
- [ ] Deployed interface
