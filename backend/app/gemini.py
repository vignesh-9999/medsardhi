import json
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


class GeminiError(RuntimeError):
    """Provider failure safe to surface without exposing credentials."""


def request_generation(model_setting: str, body: dict) -> list[dict]:
    try:
        settings = {}
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            name, separator, value = line.strip().partition("=")
            if separator and not name.startswith("#"):
                settings[name.strip()] = value.strip()
    except OSError as error:
        raise GeminiError("Gemini configuration could not be read.") from error

    key = settings.get("GEMINI_API_KEY")
    model = settings.get(model_setting, "")
    if settings.get("MOCK_MODE") != "false" or not key or not re.fullmatch(r"[\w.-]+", model, re.ASCII):
        raise GeminiError("Configure the Gemini API key and model with MOCK_MODE=false.")

    request = Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    try:
        with urlopen(request, timeout=45) as response:
            payload = json.load(response)
        candidate = payload["candidates"][0]
        if candidate.get("finishReason") != "STOP":
            raise ValueError("Incomplete response")
        return [part for part in candidate["content"]["parts"] if not part.get("thought")]
    except HTTPError as error:
        raise GeminiError(f"Gemini returned HTTP {error.code}.") from error
    except (URLError, TimeoutError) as error:
        raise GeminiError("Could not connect to Gemini.") from error
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise GeminiError("Gemini did not return a complete response.") from error

def generate(
    instructions: str,
    text: str,
    schema: dict,
    *,
    model_setting: str = "GEMINI_REASONING_MODEL",
    media: dict | None = None,
) -> dict:
    parts = [{"text": text}]
    if media is not None:
        parts.append({"inlineData": media})
    result = request_generation(model_setting, {
        "systemInstruction": {"parts": [{"text": instructions}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema},
    })
    try:
        parsed = json.loads("".join(part.get("text", "") for part in result))
        if not isinstance(parsed, dict):
            raise ValueError("Expected a JSON object")
        return parsed
    except (TypeError, ValueError) as error:
        raise GeminiError("Gemini did not return a valid JSON object.") from error
