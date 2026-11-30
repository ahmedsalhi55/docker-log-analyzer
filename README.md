# Docker Log Analyzer

A small web app that reads your Docker containers' logs and uses an LLM to explain the errors in plain words and suggest fixes.

![Screenshot](docs/screenshot.png)

## How it works

1. The app talks to Docker through the Docker socket (`/var/run/docker.sock`) and lists your containers.
2. You pick a container. The app reads its last 500 log lines.
3. It keeps only the lines that look like errors (`error`, `exception`, `traceback`, `failed`, `refused`, `timeout`, ...) plus 3 lines around each one, so stack traces stay readable.
4. It sends those lines to an LLM (Claude by default, or a local Ollama model) and shows the answer: a summary, each error explained, the likely cause, and numbered fixes.

```
app/
  main.py         FastAPI routes
  docker_logs.py  list containers, read logs, filter error lines
  llm.py          the prompt, plus the Claude and Ollama calls
  static/         the web page (plain HTML + JavaScript)
demo/             a container that crashes on purpose, for testing
```

## Run it with Docker Compose (easiest)

You need Docker Desktop (or Docker Engine with the compose plugin).

```bash
cp .env.example .env
# open .env and paste your Claude API key after ANTHROPIC_API_KEY=
docker compose up -d --build
```

Open http://localhost:8000.

Want something broken to look at? Start the demo container too:

```bash
docker compose --profile demo up -d --build
```

Click `broken-demo` in the list, then **Explain errors with AI**.

Stop everything with `docker compose --profile demo down`.

## Run it without Docker (for development)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...   # Windows PowerShell: $env:ANTHROPIC_API_KEY="sk-ant-..."
uvicorn app.main:app --reload
```

Open http://localhost:8000. Docker must be running on the same machine.

## Settings (`.env`)

| Variable | Default | What it does |
|---|---|---|
| `LLM_PROVIDER` | `anthropic` | `anthropic` for Claude, `ollama` for a local model |
| `ANTHROPIC_API_KEY` | (empty) | Your Claude API key, from https://console.anthropic.com |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Use `claude-sonnet-5-5` for cheaper, faster answers |
| `OLLAMA_URL` | `http://host.docker.internal:11434` | Where Ollama runs |
| `OLLAMA_MODEL` | `llama3.1` | Any model you pulled with `ollama pull` |
| `LOG_TAIL` | `500` | How many log lines to read |

### Using Ollama instead (free, runs on your computer)

```bash
ollama pull llama3.1
```

Then set `LLM_PROVIDER=ollama` in `.env` and restart with `docker compose up -d`.

## API

| Method | Path | What it returns |
|---|---|---|
| GET | `/api/containers` | All containers with name, image, status, exit code |
| GET | `/api/containers/{id}/logs?errors_only=true&tail=500` | Log lines |
| POST | `/api/containers/{id}/analyze` | The AI explanation (body: `{"errors_only": true, "tail": 500}`) |

FastAPI also gives you interactive docs at http://localhost:8000/docs.

## Good to know

- **Security:** mounting the Docker socket gives the app a lot of power over Docker. Only run this on your own machine, and don't expose port 8000 to the internet. The app itself only reads.
- **Privacy:** log lines are sent to the LLM provider. Logs can contain secrets (tokens, passwords). Use Ollama if logs must stay on your machine.
- **Cost:** at most 400 lines are sent per analysis, so each click costs a few cents or less with Claude.
- If no error lines are found, the last 50 lines are sent instead, so the AI can still say whether anything looks wrong.
- When Claude's safety filter declines a request, it retries on a fallback model automatically (`fallbacks: "default"`).

## Ideas for next steps

- Stream the answer word by word instead of waiting for the full reply
- Watch a container and analyze automatically when it crashes
- Save past analyses
- Chat follow-up questions about the same logs
