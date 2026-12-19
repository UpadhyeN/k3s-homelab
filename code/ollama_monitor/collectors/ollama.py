import json
from urllib.request import Request, urlopen


def collect(base_url: str, model: str, timeout: int) -> dict[str, float]:
    """Measure generation speed using a repeatable, bounded benchmark."""
    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": "Write 100 short sentences about everyday objects, one per line.",
            }
        ],
        "stream": False,
        "think": False,
        "options": {"num_predict": 128, "temperature": 0},
    }
    request = Request(
        f"{base_url.rstrip('/')}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=timeout) as response:
        result = json.load(response)

    if not isinstance(result, dict) or result.get("done") is not True:
        raise ValueError("Ollama returned an incomplete chat response")

    return {"tokens_per_second": tokens_per_second(result)}


def tokens_per_second(result: dict) -> float:
    count = result.get("eval_count")
    duration = result.get("eval_duration")
    if type(count) is not int or count <= 0:
        raise ValueError("Ollama returned an invalid generated token count")
    if type(duration) is not int or duration <= 0:
        raise ValueError("Ollama returned an invalid generation duration")

    return count * 1_000_000_000 / duration
