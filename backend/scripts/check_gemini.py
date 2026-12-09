"""Send a nonclinical test prompt to the configured Gemini Developer API."""
import json
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


def main() -> int:
    try:
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
    except OSError:
        print("Cannot read backend/.env.", file=sys.stderr)
        return 1

    settings = {}
    for line in lines:
        name, separator, value = line.strip().partition("=")
        if separator and not name.startswith("#"):
            settings[name.strip()] = value.strip()

    if settings.get("MOCK_MODE") != "false":
        print("Set MOCK_MODE=false in backend/.env.", file=sys.stderr)
        return 1
    key = settings.get("GEMINI_API_KEY")
    if not key:
        print("Set GEMINI_API_KEY in backend/.env.", file=sys.stderr)
        return 1
    model = settings.get("GEMINI_REASONING_MODEL", "")
    if not re.fullmatch(r"[a-zA-Z0-9._-]+", model):
        print("Set a valid GEMINI_REASONING_MODEL in backend/.env.", file=sys.stderr)
        return 1

    body = {"contents": [{"parts": [{"text": "Reply with one word: ready"}]}]}
    request = Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    try:
        with urlopen(request, timeout=30) as response:
            payload = json.load(response)
        parts = payload["candidates"][0]["content"]["parts"]
        if not any(part.get("text", "").strip() and not part.get("thought") for part in parts):
            raise ValueError("No generated text")
    except HTTPError as error:
        print(f"Gemini returned HTTP {error.code}. Check project access and quota.", file=sys.stderr)
        return 1
    except (URLError, TimeoutError):
        print("Could not connect to Gemini.", file=sys.stderr)
        return 1
    except (KeyError, IndexError, TypeError, ValueError):
        print("Gemini did not return a generated text response.", file=sys.stderr)
        return 1

    print(f"Gemini generated a response using {model}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
