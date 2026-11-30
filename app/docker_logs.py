"""Read containers and their logs through the Docker socket."""
import re

import docker

# Words that usually mean something went wrong.
ERROR_PATTERN = re.compile(
    r"\b(error|err|exception|traceback|fatal|panic|critical|failed|failure|"
    r"refused|denied|timeout|timed out|segfault|oom|killed|unhealthy)\b",
    re.IGNORECASE,
)


def get_client():
    # Uses /var/run/docker.sock (or DOCKER_HOST) automatically.
    return docker.from_env()


def list_containers():
    client = get_client()
    result = []
    for c in client.containers.list(all=True):
        result.append({
            "id": c.short_id,
            "name": c.name,
            "image": c.image.tags[0] if c.image.tags else c.image.short_id,
            "status": c.status,
            "exit_code": c.attrs.get("State", {}).get("ExitCode"),
        })
    return result


def get_logs(container_id: str, tail: int = 500) -> list[str]:
    client = get_client()
    container = client.containers.get(container_id)
    raw = container.logs(tail=tail, stdout=True, stderr=True, timestamps=False)
    return raw.decode("utf-8", errors="replace").splitlines()


def filter_errors(lines: list[str], context: int = 3) -> list[str]:
    """Keep error lines plus a few lines around them (stack traces need context)."""
    keep = set()
    for i, line in enumerate(lines):
        if ERROR_PATTERN.search(line):
            keep.update(range(max(0, i - context), min(len(lines), i + context + 1)))
    out, prev = [], None
    for i in sorted(keep):
        if prev is not None and i != prev + 1:
            out.append("...")
        out.append(lines[i])
        prev = i
    return out
