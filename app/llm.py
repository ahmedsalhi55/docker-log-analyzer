"""Send error logs to an LLM and get an explanation back."""
import os

import httpx

SYSTEM_PROMPT = """You are a senior DevOps engineer helping a beginner debug a Docker container.
You get log lines from one container. Reply in Markdown with these sections:

## Summary
One or two sentences: what is going wrong.

## Errors explained
For each distinct error: quote the key line, then explain in plain words what it means.

## Likely cause
The most probable root cause, and how sure you are.

## Suggested fixes
Numbered, concrete steps (commands, config or code changes). Put the most likely fix first.

If the logs show no real problem, say so plainly. Do not invent errors that are not in the logs."""


def build_prompt(container: dict, lines: list[str]) -> str:
    return (
        f"Container: {container.get('name')} (image: {container.get('image')}, "
        f"status: {container.get('status')}, exit code: {container.get('exit_code')})\n\n"
        "Logs:\n```\n" + "\n".join(lines) + "\n```"
    )


def analyze(container: dict, lines: list[str]) -> dict:
    provider = os.getenv("LLM_PROVIDER", "anthropic").lower()
    prompt = build_prompt(container, lines)
    if provider == "ollama":
        return _ollama(prompt)
    return _anthropic(prompt)


def _anthropic(prompt: str) -> dict:
    import anthropic

    if not os.getenv("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY is not set. Add it to your .env file.")
    model = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
    client = anthropic.Anthropic()
    response = client.beta.messages.create(
        model=model,
        max_tokens=16000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": "medium"},
        # If a safety filter declines, retry automatically on a fallback model.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("The model declined to analyze these logs.")
    text = "".join(b.text for b in response.content if b.type == "text")
    return {"provider": "anthropic", "model": response.model, "analysis": text}


def _ollama(prompt: str) -> dict:
    url = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "llama3.1")
    r = httpx.post(
        f"{url}/api/chat",
        json={
            "model": model,
            "stream": False,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        },
        timeout=300,
    )
    r.raise_for_status()
    return {"provider": "ollama", "model": model, "analysis": r.json()["message"]["content"]}
