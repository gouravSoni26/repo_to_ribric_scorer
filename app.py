"""
Repo-to-Rubric Scorer
=====================
Full-stack Gradio app that:
  1. Fetches rubric from Supabase (fallback: rubric_fallback.json)
  2. Fetches README + main file from a GitHub repo
  3. Scores the repo using local Llama 3.2:1b via Ollama
  4. Saves results to Supabase
  5. Displays score, breakdown table, and feedback in Gradio UI

Run:
  pip install -r requirements.txt
  copy .env.example .env    # fill in your values
  python app.py
"""

import os
import json
import re
import time
import requests
from dotenv import load_dotenv
from github import Github, GithubException
from supabase import create_client, Client
import gradio as gr

# Windows-safe: load .env from the same folder as this script
load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# ─── Config ──────────────────────────────────────────────────────────────────

GITHUB_PAT      = os.getenv("GITHUB_PAT", "")
SUPABASE_URL    = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY    = os.getenv("SUPABASE_KEY", "")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL", "llama3.2:1b")

MAIN_FILE_CANDIDATES = [
    "app.py", "main.py", "index.py", "server.py",
    "bot.py", "run.py", "src/app.py", "src/main.py"
]


# ─── Supabase Client ─────────────────────────────────────────────────────────

def get_supabase() -> Client | None:
    if not SUPABASE_URL or not SUPABASE_KEY:
        return None
    try:
        return create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception as e:
        print(f"[Supabase] Connection error: {e}")
        return None


# ─── Step 1: Fetch Rubric ─────────────────────────────────────────────────────

def get_rubric() -> list[dict]:
    """Fetch rubric from Supabase. Falls back to local JSON if unavailable."""
    sb = get_supabase()
    if sb:
        try:
            result = sb.table("challenge_rubric").select("*").execute()
            if result.data:
                print(f"[Rubric] Loaded {len(result.data)} criteria from Supabase.")
                return result.data
        except Exception as e:
            print(f"[Rubric] Supabase fetch failed: {e}. Using fallback.")

    fallback_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rubric_fallback.json")
    if os.path.exists(fallback_path):
        with open(fallback_path) as f:
            data = json.load(f)
        print(f"[Rubric] Loaded {len(data)} criteria from fallback file.")
        return data

    raise RuntimeError("No rubric available.")


# ─── Step 2: Fetch Repo Contents ─────────────────────────────────────────────

def parse_github_url(url: str) -> tuple[str, str]:
    url = url.strip().rstrip("/")
    match = re.search(r"github\.com[:/]([^/]+)/([^/\s]+?)(?:\.git)?$", url)
    if not match:
        raise ValueError(f"Cannot parse GitHub URL: {url}")
    return match.group(1), match.group(2)


def fetch_repo_contents(repo_url: str) -> dict:
    owner, repo_name = parse_github_url(repo_url)
    g = Github(GITHUB_PAT) if GITHUB_PAT else Github()

    try:
        repo = g.get_repo(f"{owner}/{repo_name}")
    except GithubException as e:
        raise ValueError(f"GitHub error: {e.data.get('message', str(e))}")

    readme_content = ""
    try:
        readme = repo.get_readme()
        readme_content = readme.decoded_content.decode("utf-8", errors="replace")
    except GithubException:
        readme_content = "(No README found)"

    main_content = ""
    main_file_name = "not found"
    for candidate in MAIN_FILE_CANDIDATES:
        try:
            file_obj = repo.get_contents(candidate)
            main_content = file_obj.decoded_content.decode("utf-8", errors="replace")
            main_file_name = candidate
            break
        except GithubException:
            continue

    return {
        "readme": readme_content,
        "main_file": main_content,
        "main_file_name": main_file_name,
    }


def truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n[truncated]"


# ─── Step 3: Build Prompt ────────────────────────────────────────────────────

def build_prompt(code_bundle: dict, rubric: list[dict]) -> str:
    """
    Simplified prompt for Llama 3.2:1b.
    Key insight: pre-fill the JSON template so the model just replaces values.
    Keep total input under 1500 chars for reliable output from the 1b model.
    """
    rubric_lines = "\n".join(
        f"{i+1}. {c['name']} (max {c['max_points']} pts)"
        for i, c in enumerate(rubric)
    )

    readme_short = truncate(code_bundle["readme"], 600)
    main_short   = truncate(code_bundle["main_file"], 600)

    code_section = f"README:\n{readme_short}"
    if main_short:
        code_section += f"\n\nCODE:\n{main_short}"

    template = json.dumps({
        "criteria": [
            {
                "criterion": c["name"],
                "score": 0,
                "max": c["max_points"],
                "comment": "your comment here"
            }
            for c in rubric
        ],
        "total_score": 0,
        "feedback": "your 1-2 sentence summary here"
    })

    return (
        "Score this GitHub project. Return JSON only. No text outside the JSON.\n\n"
        f"RUBRIC:\n{rubric_lines}\n\n"
        f"PROJECT:\n{code_section}\n\n"
        f"Fill in scores and comments, return this JSON:\n{template}"
    )


# ─── Step 4: Call Local LLM ──────────────────────────────────────────────────

def call_ollama(prompt: str) -> str:
    url = f"{OLLAMA_BASE_URL}/api/generate"
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": 1000,
        }
    }
    try:
        resp = requests.post(url, json=payload, timeout=180)
        resp.raise_for_status()
        return resp.json().get("response", "")
    except requests.exceptions.ConnectionError:
        raise RuntimeError(f"Cannot connect to Ollama at {OLLAMA_BASE_URL}. Run: ollama serve")
    except requests.exceptions.Timeout:
        raise RuntimeError("Ollama timed out. Try again.")


def parse_llm_response(raw: str) -> dict:
    raw = re.sub(r"```json|```", "", raw).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON found in LLM response:\n{raw[:300]}")
    return json.loads(match.group())


def local_llm_analyze(code_bundle: dict, rubric: list[dict]) -> dict:
    prompt = build_prompt(code_bundle, rubric)
    raw = call_ollama(prompt)
    print(f"\n[LLM Raw Response]:\n{raw[:600]}\n")

    try:
        result = parse_llm_response(raw)
    except (json.JSONDecodeError, ValueError) as e:
        print(f"[LLM] Parse failed ({e}). Retrying with minimal prompt...")
        retry_prompt = (
            "Return only this JSON with real scores filled in. Nothing else before or after:\n"
            + json.dumps({
                "criteria": [
                    {"criterion": c["name"], "score": 0, "max": c["max_points"], "comment": ""}
                    for c in rubric
                ],
                "total_score": 0,
                "feedback": ""
            })
        )
        raw = call_ollama(retry_prompt)
        print(f"\n[LLM Retry Response]:\n{raw[:600]}\n")
        result = parse_llm_response(raw)

    total = result.get("total_score", 0)
    try:
        total = int(total)
    except (TypeError, ValueError):
        total = 0
    result["total_score"] = max(0, min(100, total))

    return result


# ─── Step 5: Save to Supabase ─────────────────────────────────────────────────

def save_results(repo_url: str, result: dict) -> bool:
    sb = get_supabase()
    if not sb:
        print("[Save] Supabase not configured — skipping.")
        return False
    try:
        sb.table("scores").insert({
            "repo_url":       repo_url,
            "total_score":    result.get("total_score", 0),
            "breakdown_json": result.get("criteria", []),
            "feedback_text":  result.get("feedback", ""),
        }).execute()
        print("[Save] Saved to Supabase.")
        return True
    except Exception as e:
        print(f"[Save] Failed: {e}")
        return False


# ─── Gradio Pipeline ─────────────────────────────────────────────────────────

def check_ollama_health() -> bool:
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        return resp.status_code == 200
    except Exception:
        return False


def evaluate_repo(repo_url: str):
    log = []

    def step(msg):
        log.append(f"✅ {msg}")
        return "\n".join(log)

    def warn(msg):
        log.append(f"⚠️  {msg}")
        return "\n".join(log)

    def err(msg):
        log.append(f"❌ {msg}")
        return "\n".join(log)

    if not repo_url or not repo_url.strip():
        yield err("Please enter a GitHub repository URL."), "", "", ""
        return

    repo_url = repo_url.strip()

    yield step("Checking Ollama connection..."), "", "", ""
    if not check_ollama_health():
        yield err(f"Ollama not running at {OLLAMA_BASE_URL}. Run: ollama serve"), "", "", ""
        return

    yield step("Loading rubric..."), "", "", ""
    try:
        rubric = get_rubric()
        yield step(f"Rubric loaded ({len(rubric)} criteria)."), "", "", ""
    except Exception as e:
        yield err(f"Rubric load failed: {e}"), "", "", ""
        return

    yield step("Fetching repo from GitHub..."), "", "", ""
    try:
        code_bundle = fetch_repo_contents(repo_url)
        yield step(f"README fetched. Main file: {code_bundle['main_file_name']}"), "", "", ""
    except ValueError as e:
        yield err(str(e)), "", "", ""
        return
    except Exception as e:
        yield err(f"GitHub error: {e}"), "", "", ""
        return

    yield step(f"Evaluating with {OLLAMA_MODEL}... (30-90 seconds)"), "", "", ""
    t_start = time.time()
    try:
        result = local_llm_analyze(code_bundle, rubric)
        elapsed = round(time.time() - t_start, 1)
        yield step(f"Evaluation done in {elapsed}s."), "", "", ""
    except RuntimeError as e:
        yield err(str(e)), "", "", ""
        return
    except Exception as e:
        yield err(f"LLM analysis failed: {e}"), "", "", ""
        return

    yield step("Saving to Supabase..."), "", "", ""
    saved = save_results(repo_url, result)
    if saved:
        yield step("Saved."), "", "", ""
    else:
        yield warn("Not saved — Supabase unavailable."), "", "", ""

    total_score = result.get("total_score", 0)
    feedback    = result.get("feedback", "No feedback returned.")
    criteria    = result.get("criteria", [])

    score_display = f"## 🏆 Score: {total_score} / 100"

    table_lines = ["| Criterion | Score | Max | Comment |", "|-----------|-------|-----|---------|"]
    for c in criteria:
        table_lines.append(
            f"| {c.get('criterion','?')} | {c.get('score','?')} | {c.get('max','?')} | {c.get('comment','—')} |"
        )
    table_md = "\n".join(table_lines)

    yield "\n".join(log) + "\n\n🎉 Done!", score_display, table_md, feedback


# ─── Gradio UI ────────────────────────────────────────────────────────────────

CSS = """
#score-display {
    text-align: center;
    font-size: 2em;
    padding: 20px;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    border-radius: 12px;
    margin: 10px 0;
}
"""

with gr.Blocks(title="Repo-to-Rubric Scorer") as demo:

    gr.Markdown("""
    # 🔍 Repo-to-Rubric Scorer
    Paste a GitHub repository URL to evaluate it against the hackathon rubric.
    All analysis runs **locally** using Llama 3.2:1b — your code never leaves this machine.
    """)

    with gr.Row():
        url_input = gr.Textbox(
            label="GitHub Repository URL",
            placeholder="https://github.com/owner/repo-name",
            scale=4
        )
        evaluate_btn = gr.Button("🚀 Evaluate", variant="primary", scale=1)

    log_output = gr.Textbox(
        label="📋 Processing Log",
        lines=8,
        interactive=False
    )

    with gr.Row():
        with gr.Column(scale=1):
            score_output = gr.Markdown(value="", elem_id="score-display")
        with gr.Column(scale=2):
            feedback_output = gr.Textbox(
                label="💬 Feedback",
                lines=4,
                interactive=False
            )

    table_output = gr.Markdown(label="📊 Criterion Breakdown", value="")

    gr.Examples(
        examples=[
            ["https://github.com/realpython/reader"],
            ["https://github.com/teknium1/GPTeacher"],
        ],
        inputs=url_input,
        label="Try an example"
    )

    gr.Markdown("---\n**Stack:** Gradio · Llama 3.2:1b (Ollama) · Supabase · GitHub API")

    evaluate_btn.click(
        fn=evaluate_repo,
        inputs=[url_input],
        outputs=[log_output, score_output, table_output, feedback_output],
    )

    url_input.submit(
        fn=evaluate_repo,
        inputs=[url_input],
        outputs=[log_output, score_output, table_output, feedback_output],
    )


# ─── Entry Point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 55)
    print("  Repo-to-Rubric Scorer")
    print("=" * 55)
    print(f"  Model   : {OLLAMA_MODEL} @ {OLLAMA_BASE_URL}")
    print(f"  Supabase: {'configured' if SUPABASE_URL else 'NOT configured'}")
    print(f"  GitHub  : {'PAT set' if GITHUB_PAT else 'no PAT (rate-limited)'}")
    print("=" * 55)
    print("  App running at: http://localhost:7860")
    print("  Press Ctrl+C to stop.")
    print("=" * 55)

    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True,
        theme=gr.themes.Soft(),
        css=CSS
    )
