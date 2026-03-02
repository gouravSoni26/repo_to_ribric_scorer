# 🔍 Repo-to-Rubric Scorer — Windows Setup Guide

**Stack:** Gradio · Llama 3.2:1b (Ollama) · Supabase · GitHub API  
**Privacy:** 100% local inference — code never leaves your machine.

---

## ✅ Prerequisites — Install These First

### 1. Python 3.10 or higher
- Download from: https://www.python.org/downloads/
- During install: ✅ **Check "Add Python to PATH"** (critical — don't skip this)
- Verify in Command Prompt:
```cmd
python --version
```

### 2. Ollama for Windows
- Download from: https://ollama.com/download/windows
- Run the `.exe` installer — it installs as a Windows service automatically
- Ollama starts itself in the background after install
- Verify it's running — open your browser and go to:
```
http://localhost:11434
```
You should see: `Ollama is running`

### 3. Git (optional but recommended)
- Download from: https://git-scm.com/download/win
- Use default settings during install

---

## 🚀 Setup — Step by Step

### Step 1 — Pull the AI model
Open **Command Prompt** (search "cmd" in Start menu):
```cmd
ollama pull llama3.2:1b
```
This downloads ~700MB. Do it once on good WiFi.

Verify it downloaded:
```cmd
ollama list
```
You should see `llama3.2:1b` in the list.

---

### Step 2 — Set up your project folder

Create a folder for the project (example: `C:\Projects\repo-scorer`).  
Place all downloaded files into that folder:

```
C:\Projects\repo-scorer\
    app.py
    requirements.txt
    rubric_fallback.json
    supabase_setup.sql
    .env.example
    README.md
```

Open Command Prompt **in that folder**:
- Navigate to the folder in File Explorer
- Click the address bar, type `cmd`, press Enter
- OR in Command Prompt: `cd C:\Projects\repo-scorer`

---

### Step 3 — Create a virtual environment (recommended on Windows)

A virtual environment keeps your project's packages separate from the rest of Python.

```cmd
python -m venv venv
```

Activate it:
```cmd
venv\Scripts\activate
```

Your prompt should now show `(venv)` at the start. **Always activate this before running the app.**

> ⚠️ If you get a "running scripts is disabled" error, run this once in PowerShell as Admin:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```
> Then try activating again in Command Prompt (not PowerShell).

---

### Step 4 — Install Python packages

With your virtual environment active:
```cmd
pip install -r requirements.txt
```

This installs: gradio, supabase, PyGithub, requests, python-dotenv.

---

### Step 5 — Set up your .env file

In File Explorer, copy `.env.example` and rename the copy to `.env`

> ⚠️ Windows hides file extensions by default. In File Explorer:  
> View → Show → ✅ File name extensions  
> Now you can see and rename `.env.example` → `.env`

Open `.env` with Notepad and fill in your 3 values:

```
GITHUB_PAT=ghp_your_token_here
SUPABASE_URL=https://your-project-id.supabase.co
SUPABASE_KEY=your_anon_key_here
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:1b
```

**Getting your GitHub PAT:**
1. Go to https://github.com/settings/tokens
2. Click "Generate new token (classic)"
3. Give it a name, set expiry, check `repo` scope
4. Copy the token immediately (you won't see it again)

**Getting your Supabase credentials:**
1. Go to https://supabase.com → your project
2. Settings → API
3. Copy "Project URL" → `SUPABASE_URL`
4. Copy "anon public" key → `SUPABASE_KEY`

---

### Step 6 — Set up Supabase database

1. Go to https://supabase.com → your project → **SQL Editor**
2. Click **New Query**
3. Open `supabase_setup.sql` in Notepad, select all (Ctrl+A), copy (Ctrl+C)
4. Paste into Supabase SQL Editor
5. Click **Run**

You should see the `challenge_rubric` and `scores` tables appear in **Table Editor**.

---

## ▶️ Running the App — Every Time

You need **two Command Prompt windows** open simultaneously.

### Window 1 — Start Ollama

On Windows, Ollama runs as a background service after installation.  
**Check if it's already running:**
```cmd
ollama list
```
If it responds → Ollama is running, nothing else needed.

If you get an error → start it manually:
```cmd
ollama serve
```
Keep this window open.

---

### Window 2 — Start the App

Navigate to your project folder and activate the virtual environment:
```cmd
cd C:\Projects\repo-scorer
venv\Scripts\activate
python app.py
```

You should see:
```
=======================================================
  Repo-to-Rubric Scorer
=======================================================
  Model   : llama3.2:1b @ http://localhost:11434
  Supabase: configured
  GitHub  : PAT set
=======================================================
  App running at: http://localhost:7860
  Press Ctrl+C to stop.
=======================================================
```

Open your browser and go to: **http://localhost:7860**

---

## 📋 Windows Daily Checklist

**One-time setup (already done):**
- [x] Python installed with "Add to PATH" checked
- [x] Ollama installed
- [x] `ollama pull llama3.2:1b` completed
- [x] Virtual environment created
- [x] `pip install -r requirements.txt` run
- [x] `.env` file filled in
- [x] Supabase SQL script run

**Every time you use the app:**
- [ ] Open Command Prompt in project folder
- [ ] Run `venv\Scripts\activate`
- [ ] Verify Ollama is running: `ollama list`
- [ ] Run `python app.py`
- [ ] Open http://localhost:7860

---

## 🛠️ Windows Troubleshooting

### ❌ `python` is not recognized
Python wasn't added to PATH during install.  
Fix: Uninstall Python, reinstall, and check "Add Python to PATH" on the first screen.  
Or manually add it: Search "Edit environment variables" in Start → add Python's install path.

---

### ❌ `venv\Scripts\activate` gives a red error about scripts
Run this once in **PowerShell as Administrator**:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```
Then go back to regular Command Prompt and try again.

---

### ❌ "Cannot connect to Ollama"
Ollama may not be running. Try:
```cmd
ollama serve
```
If it says "address already in use" → Ollama is already running as a background service. That's fine.  
Open Task Manager → look for `ollama.exe` in the background processes list to confirm.

---

### ❌ `.env` file not being read / credentials not found
- Make sure the file is named exactly `.env` (not `.env.txt` or `env`)
- It must be in the same folder as `app.py`
- Check File Explorer has "file extensions" visible so you can confirm the name
- Make sure there are no spaces around the `=` signs in the file

---

### ❌ `pip install` fails or packages not found
Make sure your virtual environment is activated — you should see `(venv)` at the start of the prompt. If not:
```cmd
venv\Scripts\activate
pip install -r requirements.txt
```

---

### ❌ Port 7860 already in use
Another app is using that port. Stop it, or change the port in `app.py`:
```python
# Bottom of app.py — change 7860 to any free port e.g. 7861
demo.launch(server_name="0.0.0.0", server_port=7861)
```

---

### ❌ Firewall blocks Ollama or Gradio
Windows Firewall may ask for permission when Ollama or Gradio first runs.  
Click **"Allow access"** on both prompts. If you missed it:  
Control Panel → Windows Defender Firewall → Allow an app → find `ollama.exe` and `python.exe` → check both Private and Public.

---

## 🗄️ Supabase Quick Reference

| What you need | Where to find it |
|--------------|-----------------|
| `SUPABASE_URL` | Project → Settings → API → Project URL |
| `SUPABASE_KEY` | Project → Settings → API → anon/public key |
| View scores after evaluation | Table Editor → scores |
| Edit rubric criteria | Table Editor → challenge_rubric |
| Re-run SQL setup | SQL Editor → paste supabase_setup.sql |

**To view results after demo:**  
Supabase dashboard → Table Editor → scores → you'll see every repo evaluated with its score and timestamp.

---

## 📁 Final Folder Structure

```
C:\Projects\repo-scorer\
│
├── venv\                    ← virtual environment (auto-created, don't touch)
├── app.py                   ← THE app — run this
├── requirements.txt         ← pip install -r this once
├── rubric_fallback.json     ← auto-used if Supabase is down
├── supabase_setup.sql       ← paste into Supabase SQL Editor once
├── .env                     ← YOUR secrets (never share this)
├── .env.example             ← template (safe to share)
└── README.md                ← this file
```
