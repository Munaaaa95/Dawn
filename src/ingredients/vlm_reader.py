"""Read the ingredient text on a label photo with a vision model on OpenRouter.

The model only transcribes. Deciding what is flagged stays in matcher.py.
Settings come from .env in the repo root (never commit that file).
"""
import base64
import mimetypes
import os
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent.parent

PROMPT = """Transcribe the ingredient list or lists on this product label.

Rules:
- Copy the text exactly as printed, including spelling mistakes. Do not correct, complete, translate or reorder anything.
- If part of the text cannot be read, write [unreadable] in its place. Never guess.
- Start each list with its printed heading, such as INGREDIENTS:
- If there is no ingredient list in the image, reply with exactly: NO INGREDIENT LIST
- Reply with the transcription only."""


# for packaging checks, which need the text outside the ingredient list
PROMPT_ALL = """Transcribe all the text printed on this product packaging.

Rules:
- Copy the text exactly as printed, including spelling mistakes and registration numbers. Do not translate.
- If part of the text cannot be read, write [unreadable] in its place. Never guess.
- Reply with the transcription only."""


class VLMError(RuntimeError):
    """The model did not return a usable transcription. "retry" is False when trying again cannot help."""

    def __init__(self, message, retry=True):
        super().__init__(message)
        self.retry = retry


def load_env(path=ROOT / ".env"):
    if Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                name, value = line.split("=", 1)
                os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


def read_label(image_path, model=None, timeout=90, prompt=PROMPT):
    """Return {"text", "model", "usage"}; raise VLMError if there is no complete answer."""
    load_env()
    key = os.environ.get("OPENROUTER_API_KEY")
    model = model or os.environ.get("VLM_MODEL")
    if not key or not model:
        raise VLMError("Set OPENROUTER_API_KEY and VLM_MODEL in .env", retry=False)
    base = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
    mime = mimetypes.guess_type(str(image_path))[0] or "image/jpeg"
    data = base64.b64encode(Path(image_path).read_bytes()).decode()
    try:
        r = requests.post(
            f"{base}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                "temperature": 0,
                "max_tokens": 4000,
                "messages": [{"role": "user", "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}},
                ]}],
            },
            timeout=timeout,
        )
        body = r.json()
    except requests.ConnectionError as e:
        raise VLMError(f"Request failed: {type(e).__name__}", retry=False) from e      # no internet
    except (requests.RequestException, ValueError) as e:
        raise VLMError(f"Request failed: {type(e).__name__}") from e
    if not r.ok or body.get("error"):
        # a rejected key or an empty balance will not fix itself in a few seconds
        raise VLMError(f"HTTP {r.status_code}: {body.get('error')}", retry=r.status_code not in (401, 402, 403))
    choice = (body.get("choices") or [{}])[0]
    text = ((choice.get("message") or {}).get("content") or "").strip()
    if not text or choice.get("finish_reason") != "stop":
        raise VLMError(f"Incomplete answer (finish_reason={choice.get('finish_reason')})")
    return {"text": text, "model": body.get("model", model), "usage": body.get("usage", {})}
