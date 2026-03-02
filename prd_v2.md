# Repo-to-Rubric Scorer — PRD (v2)

---

## 📝 Abstract

The Repo-to-Rubric Scorer is a locally-run tool that allows event participants to paste a GitHub repository URL and receive an automated score (1–100) based on a pre-defined rubric stored in Supabase. Evaluation is performed by a local Llama 3.2:1b model via Ollama, ensuring no code leaves the participant's machine. The frontend and backend are unified in a single Gradio application — no separate server or deployment needed. The v1 goal is a reliable, demo-ready application that runs entirely on one machine.

---

## 🎯 Business Objectives

- Deliver a working demo of automated repo evaluation at the event
- Give participants actionable feedback before final judging
- Showcase local AI inference as a privacy-preserving evaluation method
- Reduce manual grading effort for organizers

---

## 📊 KPI

| GOAL | METRIC | QUESTION |
|------|--------|----------|
| Demo Reliability | Zero crashes during live demo | Does the app complete an end-to-end evaluation without error? |
| Speed | Evaluation completes in < 60 seconds | Is the UX fast enough to feel responsive on stage? |
| Score Accuracy | Qualitative reviewer agrees with score direction | Does the LLM score align with human gut-check? |

> **Note:** Success for v1 is functional correctness, not growth metrics.

---

## 🏆 Success Criteria

- App runs end-to-end without crashing during the live demo
- Given a valid GitHub URL, the app returns a score, JSON breakdown, and text feedback
- Output is readable and meaningful to a non-technical audience
- Rubric loads correctly from Supabase on app start

---

## 🏗️ Architecture Decision

**Chosen Pattern: Gradio Unified App (Frontend + Backend in Python)**

```
┌─────────────────────────────────────────────┐
│               LOCAL MACHINE                  │
│                                              │
│  ┌──────────────┐     ┌───────────────────┐  │
│  │  Gradio UI   │────▶│  Python Backend   │  │
│  │ localhost:   │     │  (same process)   │  │
│  │    7860      │     └────────┬──────────┘  │
│  └──────────────┘              │              │
│                        ┌───────┴────────┐     │
│                        │               │     │
│               ┌────────▼──┐   ┌────────▼──┐  │
│               │  Ollama   │   │  GitHub   │  │
│               │ :11434    │   │    API    │  │
│               │Llama3.2:1b│   └───────────┘  │
│               └───────────┘                  │
└──────────┬──────────────────────────────────┘
           │ HTTPS (Supabase SDK)
     ┌─────▼──────┐
     │  Supabase  │
     │  (hosted)  │
     │ - rubric   │
     │ - scores   │
     └────────────┘
```

**Why Gradio (not FastAPI + React):**

| Factor | Gradio | FastAPI + React |
|--------|--------|-----------------|
| Setup time | ~10 minutes | ~2–3 hours |
| Demo crash risk | Low (1 process) | Higher (2 processes + CORS) |
| UI customization | Moderate | Full |
| Best for | Demo day | Production app |

**Decision: Gradio for v1.** All UI, routing, and logic live in one Python file. If a production-grade custom frontend is needed in v2, expose the backend as a FastAPI service and connect any frontend via `POST /evaluate`.

---

## 🚶 User Journeys

**Participant Journey:**
A participant navigates to the Gradio app at `localhost:7860`. They paste their GitHub repo URL into the input field and click "Evaluate." A live processing log shows progress. Within ~60 seconds, a score gauge, criterion breakdown table, and short text feedback appear. The participant uses this to improve their submission before the deadline.

---

## 📖 Scenarios

- **Happy path:** Valid public GitHub URL → README + main file fetched → rubric loaded from Supabase → LLM scores each criterion → results displayed and saved to Supabase
- **Invalid URL:** User pastes a broken or private URL → app shows a clear error without crashing
- **Missing main file:** Repo has README only → app evaluates README only and notes the gap
- **Supabase unavailable:** Falls back to a locally cached rubric JSON file
- **LLM returns bad JSON:** Auto-retry once with a repair instruction; show graceful error if still invalid

---

## 🕹️ User Flow

1. App starts → `get_rubric()` fetches criteria from Supabase (fallback: local JSON)
2. User pastes GitHub repo URL
3. User clicks "Evaluate"
4. Processing log streams: "Fetching README…", "Reading main file…", "Evaluating…"
5. `fetch_repo_contents(url)` retrieves README.md + primary app file via GitHub API
6. `local_llm_analyze(code, rubric)` sends structured prompt to Llama 3.2:1b via Ollama
7. LLM returns JSON score breakdown + text feedback
8. UI renders: score number (large), criterion table, feedback markdown
9. `save_results()` writes to Supabase Scores table
10. User reads feedback, optionally re-runs

---

## 🧰 Functional Requirements

| SECTION | SUB-SECTION | USER STORY & EXPECTED BEHAVIORS | SCREENS |
|--------|-------------|----------------------------------|---------|
| Input | GitHub URL field | Participant pastes URL; field accepts any string | Screen 1 |
| Input | Evaluate button | Triggers full pipeline; shows spinner while processing | Screen 1 |
| Processing | Log stream | Step-by-step status so user sees progress | Screen 2 |
| Output | Score display | Large numeric score (1–100) | Screen 3 |
| Output | Criterion table | Per-criterion score, max, and comment | Screen 3 |
| Output | Text feedback | 2–4 sentences: one strength, one improvement | Screen 3 |
| Error | Invalid URL | Friendly error message; app stays alive | Screen 1/2 |
| Error | Supabase failure | Falls back to local rubric JSON; logs warning | Screen 2 |
| Error | Bad LLM output | Retry once; show "evaluation failed" if unresolved | Screen 3 |

---

## 📐 Model Requirements

| SPECIFICATION | REQUIREMENT | RATIONALE |
|---------------|-------------|-----------|
| Open vs Proprietary | Open — Llama 3.2:1b via Ollama | Privacy: no code leaves local machine |
| Context Window | ~2,000–4,000 tokens | README + main file; keep prompts tight |
| Modalities | Text only | Static code analysis |
| Fine Tuning | Not needed for v1 | Prompt engineering sufficient |
| Latency | P50 < 30s, P95 < 60s | Must feel acceptable in live demo |
| Parameters | 1B | Hardware constraint; use very explicit prompts |

---

## 🧮 Data Requirements

- **Rubric source:** Supabase table `challenge_rubric` with columns: `id`, `name`, `description`, `max_points`
- **Fallback rubric:** `rubric_fallback.json` stored locally for Supabase outages
- **Code input:** README.md + one primary app file fetched at runtime; truncated to 1,000 tokens if oversized
- **Scores table schema:** `id`, `repo_url`, `total_score`, `breakdown_json`, `feedback_text`, `created_at`
- **No PII stored:** Only repo URL + scores; no participant identity in v1 *(Assumption)*

---

## 💬 Prompt Requirements

- Include full rubric criteria inline in the prompt
- Instruct model to return **only valid JSON** — no prose, no markdown fences
- JSON structure:
```json
{
  "criteria": [
    { "criterion": "Code Quality", "score": 18, "max": 25, "comment": "Good structure." }
  ],
  "total_score": 72,
  "feedback": "Strong modular design. Move prompt templates to a config file."
}
```
- If code is empty/unreadable: return score 0 with explanation in feedback
- Keep system prompt under 500 tokens; code content under 1,000 tokens
- Retry instruction on bad JSON: "Return only valid JSON. No explanation outside the JSON object."

---

## 🧪 Testing & Measurement

- **Smoke test:** Run 3 known repos before demo; verify non-zero scores and readable feedback
- **Edge case:** Test repo with no README → expect graceful fallback message
- **JSON validation:** Assert all required keys present in every LLM response
- **Golden set check:** Manually score 3 repos; flag if LLM delta > 20 points
- **Demo rehearsal:** Full end-to-end run on demo machine 1 hour before event
- **Fallback drill:** Simulate Supabase down; confirm local rubric loads correctly

---

## ⚠️ Risks & Mitigations

| RISK | MITIGATION |
|------|------------|
| App crashes during live demo | Full dry run 1 hour before; static fallback result on standby |
| Llama returns malformed JSON | try/except on JSON parse; retry once with repair prompt |
| GitHub API rate limit | Use authenticated PAT; 5,000 req/hr — well within demo needs |
| Supabase connection fails | Pre-cache rubric as local `rubric_fallback.json` |
| Score out of range | Validate 0–100; reject and retry if invalid |
| Context window overflow | Truncate input to 1,000 tokens; note truncation in feedback |
| Ollama not running | Check Ollama health on startup; show clear error if offline |

---

## 💰 Costs

- **Development:** Engineer time only; all tools free/open-source
- **Inference:** Free — local Ollama, no API cost
- **Supabase:** Free tier sufficient (low volume, two tables)
- **GitHub API:** Free with PAT; 5,000 requests/hour

---

## 🔗 Assumptions & Dependencies

- GitHub repos are public or PAT has read access *(Assumption)*
- Rubric pre-populated in Supabase before app launch *(Assumption)*
- Demo machine has Ollama installed and `llama3.2:1b` pulled *(Assumption)*
- Single user at a time — no concurrency needed for v1 *(Assumption)*
- Main file identified by heuristic: `app.py`, `main.py`, `index.py` *(Assumption)*
- No auth UI needed; PAT lives in `.env` *(Assumption)*
- Gradio runs on `localhost:7860`; no hosting needed *(Assumption)*

**External Dependencies:**
- Ollama + `llama3.2:1b` model (local)
- Supabase project (hosted)
- GitHub REST API
- Python: `gradio`, `supabase`, `PyGithub`, `requests`, `python-dotenv`

---

## 🔒 Compliance / Privacy / Legal

- No participant code sent to external APIs — all inference is local *(core guarantee)*
- Only repo URL stored in Supabase; no PII in v1
- Supabase project region should match event data residency requirements if applicable

---

## 📣 GTM / Rollout Plan

| Milestone | Target |
|-----------|--------|
| Environment setup + `.env` configured | Day 1 |
| Supabase tables created + rubric populated | Day 1–2 |
| GitHub fetch pipeline working | Day 2 |
| Ollama + LLM scoring pipeline working | Day 2–3 |
| Gradio UI wired end-to-end | Day 3–4 |
| Supabase save working | Day 4 |
| Smoke test with 3 repos | Day 5 |
| Demo rehearsal on target machine | Day of event, −1 hour |
| **Live demo** | Event day |

**Launch:** Single-machine local deployment at `localhost:7860`. Demo operator controls the UI.

**Fallback:** If live pipeline fails mid-demo, show a pre-run screenshot or hardcoded result to keep the presentation moving.
