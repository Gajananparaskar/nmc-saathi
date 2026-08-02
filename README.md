# NMC Saathi — A Local-Language Grievance Bot for Municipal Services

A working prototype of a multilingual (English / Hindi / Marathi, including
code-mixed text) conversational agent that lets citizens register civic
complaints in their own language, automatically classifies and routes them,
and gives municipal staff a ward/category-level dashboard.

Built as an academic project prototype for the topic *"Local Language /
Grievance Bot for Municipal Services."*

---

## 1. Problem Statement

Most Indian municipal grievance portals are English/Hindi-only, text-heavy
web forms. This excludes citizens who are more comfortable in a regional
language, have low digital literacy, or use feature phones. This project
prototypes a **local-language-first, chat-based grievance system**:
citizens type a complaint in natural, informal, often code-mixed language,
and the system automatically (a) identifies the language, (b) classifies
the complaint category and urgency, (c) extracts location/ward, and (d)
returns a trackable complaint ID with an expected resolution window — the
same mechanics IVR/WhatsApp channels would use in production.

## 2. System Architecture

```
 Citizen (chat UI / would-be WhatsApp-IVR)
        │  free text, any supported language
        ▼
 ┌────────────────────────── NLP Pipeline (nlp/pipeline.py) ──────────────────────────┐
 │  1. language_id()        script + keyword heuristic  → hi / mr / en                │
 │  2. classify_category()  TF-IDF(char n-gram) + LinearSVC  → 7 civic categories      │
 │  3. extract_entities()   regex + gazetteer  → ward, location, days-pending          │
 │  4. urgency_score()      rule-based keyword scoring  → low / medium / high          │
 └───────────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
 Conversation manager (chatbot.py) — multi-turn state machine
   • asks for location if missing
   • on completion: writes to SQLite, returns complaint ID + SLA estimate
   • also handles "check status of NMC-xxxx" queries
        │
        ▼
 Flask API (app.py) → SQLite (database.py)
        │
        ▼
 Admin dashboard (static/admin.html) — category/ward charts, status editor
```

## 3. Why These Design Choices (methodology notes for the report)

- **Character n-gram TF-IDF instead of word tokens.** Code-mixed text (Hindi/
  Marathi transliterated into Roman script, mixed with English) breaks
  standard word tokenizers and has no shared vocabulary across languages.
  Character n-grams (2–4 grams) are script- and spelling-variation-tolerant
  and are a well-established technique for code-mixed Indic NLP, avoiding
  the need for a translation step before classification.
- **Rule-based urgency & entity extraction, not a black-box model.** For a
  public-sector system, decisions that affect resolution priority should be
  auditable and explainable to a citizen who contests them. Transparent
  keyword/regex rules are a deliberate, defensible choice for a first
  version — the report should flag this as a design trade-off (recall on
  rare urgent phrasings is limited) vs. an ML urgency classifier as future
  work.
- **Hybrid architecture (ML for category, rules for urgency/entities).**
  Demonstrates that a small amount of ML, targeted at the sub-problem where
  it adds the most value (semantic category classification), plus
  transparent rules elsewhere, is a pragmatic design for a resource- and
  data-constrained government IT context.
- **SQLite instead of a DB server.** Kept the prototype dependency-free and
  portable for grading/demo purposes; swapping to Postgres for production
  is a one-line change (`database.py` isolates all SQL).

## 4. Dataset

`data/generate_dataset.py` produces a **synthetic, template-based** corpus
(`data/complaints_dataset.csv`, 576 rows) across 7 categories (water, roads,
garbage, electricity, drainage, streetlight, stray animals) in English,
Hindi, and Marathi (Romanized), with randomized location/ward/duration
slot-filling and light code-mixing (English filler phrases spliced into
Hindi/Marathi sentences).

**This is an explicit and important limitation to state in the report:**
no public dataset of real Indian-municipal grievances in regional languages
exists. Template generation is a standard workaround in low-resource NLP
prototyping but produces text that is more regular than real citizen
input. `model/eval_report.txt` shows 100% held-out accuracy — this reflects
the template's regularity, not real-world performance. A genuine
contribution for a research report would be to **replace this with a small
human-annotated or crowdsourced sample of real/simulated citizen complaints**
and re-run the same evaluation pipeline, comparing accuracy drop as a
measure of how much templated data overstates performance — a good
discussion/limitations section, or even a mini-experiment, for the paper.

## 5. Evaluation

Run `python3 model/train_model.py` to reproduce. Reports:
- Overall accuracy + per-category precision/recall/F1
- **Per-language accuracy breakdown** (hi / mr / en) — included specifically
  to let you discuss whether the model is equally robust across languages,
  which is the central research question of this topic area.
- Confusion matrix, saved to `model/eval_report.txt`

## 6. How to Run

```bash
cd grievance-bot
pip install -r requirements.txt

# 1. Generate the synthetic dataset
python3 data/generate_dataset.py

# 2. Train the category classifier
python3 model/train_model.py

# 3. (optional) seed some demo complaints through the real pipeline
python3 seed_demo.py

# 4. Run the app
python3 app.py
# Citizen chat UI:  http://localhost:5050/
# Admin dashboard:  http://localhost:5050/admin
```

## 7. Project Structure

```
grievance-bot/
├── data/
│   ├── generate_dataset.py     synthetic dataset generator
│   └── complaints_dataset.csv  generated dataset (576 rows)
├── model/
│   ├── train_model.py          trains + evaluates the category classifier
│   ├── category_classifier.pkl trained LinearSVC
│   ├── vectorizer.pkl          fitted TF-IDF vectorizer
│   └── eval_report.txt         accuracy / F1 / per-language report
├── nlp/
│   └── pipeline.py             language ID, entity extraction, urgency, classification
├── static/
│   ├── index.html              citizen chat UI
│   └── admin.html              admin analytics dashboard
├── chatbot.py                  multi-turn conversation state machine
├── database.py                 SQLite storage + SLA config
├── app.py                      Flask API + routes
├── seed_demo.py                demo/smoke-test script
└── requirements.txt
```

## 8. Limitations & Future Work (for report discussion section)

1. **Synthetic data ceiling.** Replace with real/crowdsourced complaints;
   expect accuracy to drop — quantify and discuss why.
2. **Language ID is heuristic**, not a trained classifier — struggles to
   disambiguate Hindi vs. Marathi in Roman script without stronger context;
   a fine-tuned langid model (e.g. on IndicNLP corpora) would improve this.
3. **No real ASR integration.** Production version should call the
   Bhashini ASR API (or IndicWhisper) so illiterate/elderly users can use
   voice/IVR, not just text.
4. **Location extraction relies on a small hand-built gazetteer.** Should
   be replaced with the municipal corporation's actual ward/landmark GIS
   data for real deployment.
5. **Urgency detection is keyword-based**, so it will miss urgent
   complaints phrased unusually. A supervised urgency classifier (once
   enough labeled real data exists) is natural future work, along with
   a discussion of the recall/explainability trade-off.
6. **No authentication/anti-spam layer** — needed before any real
   deployment (e.g. OTP-based phone verification via the WhatsApp Business
   API channel).
7. **Equity analysis not yet run.** With real production data, the most
   novel research extension is comparing resolution time/quality across
   the language a complaint was filed in — testing whether vernacular
   complaints are treated equitably relative to English ones.
