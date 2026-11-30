"""FastAPI app: list containers, show logs, ask an LLM to explain errors."""
import os
from pathlib import Path

import anthropic
import docker
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import docker_logs, llm

app = FastAPI(title="Docker Log Analyzer")
STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")
DEFAULT_TAIL = int(os.getenv("LOG_TAIL", "500"))
MAX_LINES_TO_LLM = 400  # keep requests small and cheap


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/containers")
def containers():
    try:
        return docker_logs.list_containers()
    except docker.errors.DockerException as e:
        raise HTTPException(503, f"Cannot reach Docker. Is /var/run/docker.sock mounted? ({e})")


def _find(container_id: str) -> dict:
    for c in docker_logs.list_containers():
        if c["id"] == container_id or c["name"] == container_id:
            return c
    raise HTTPException(404, "Container not found")


@app.get("/api/containers/{container_id}/logs")
def logs(container_id: str, tail: int = DEFAULT_TAIL, errors_only: bool = False):
    _find(container_id)
    lines = docker_logs.get_logs(container_id, tail)
    if errors_only:
        lines = docker_logs.filter_errors(lines)
    return {"lines": lines}


class AnalyzeRequest(BaseModel):
    tail: int = DEFAULT_TAIL
    errors_only: bool = True


@app.post("/api/containers/{container_id}/analyze")
def analyze(container_id: str, req: AnalyzeRequest):
    container = _find(container_id)
    all_lines = docker_logs.get_logs(container_id, req.tail)
    lines = docker_logs.filter_errors(all_lines) if req.errors_only else all_lines
    if not lines:
        # No error keywords found: fall back to the last lines so the LLM still has context.
        lines = all_lines[-50:]
    if not lines:
        return {"analysis": "This container has no logs yet.", "lines_sent": 0}
    lines = lines[-MAX_LINES_TO_LLM:]
    try:
        result = llm.analyze(container, lines)
    except RuntimeError as e:
        raise HTTPException(400, str(e))
    except anthropic.AuthenticationError:
        raise HTTPException(401, "Claude API key is invalid. Check ANTHROPIC_API_KEY.")
    except anthropic.RateLimitError:
        raise HTTPException(429, "Claude API rate limit hit. Wait a bit and try again.")
    except anthropic.APIStatusError as e:
        raise HTTPException(502, f"Claude API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        raise HTTPException(502, "Could not connect to the Claude API.")
    except Exception as e:  # e.g. Ollama not running
        raise HTTPException(502, f"LLM call failed: {e}")
    return {**result, "lines_sent": len(lines)}
