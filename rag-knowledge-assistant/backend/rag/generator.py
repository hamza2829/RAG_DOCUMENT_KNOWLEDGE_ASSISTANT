from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

from config import settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LlmResult:
    text: str


def build_prompt(*, question: str, context_blocks: list[str]) -> str:
    # Keep prompts bounded; large prompts can dramatically slow local inference.
    question = (question or "").strip()
    if len(question) > settings.max_question_chars:
        question = question[: settings.max_question_chars]

    context = "\n\n".join(context_blocks).strip()
    if len(context) > settings.max_context_chars:
        context = context[: settings.max_context_chars]
    return (
        "You are a careful enterprise document assistant.\n"
        "Answer ONLY using the provided context.\n"
        "If the answer is not in context, say exactly: Not found in documents.\n\n"
        "--- CONTEXT START ---\n"
        f"{context}\n"
        "--- CONTEXT END ---\n\n"
        f"Question: {question}\n"
        "Answer:\n"
    )


def generate_with_ollama(prompt: str) -> LlmResult:
    url = f"{settings.ollama_base_url.rstrip('/')}/api/generate"
    payload = {
        "model": settings.ollama_model,
        "prompt": prompt,
        "stream": False,
        "keep_alive": settings.ollama_keep_alive,
        "options": {
            "num_predict": settings.ollama_num_predict,
            "temperature": settings.ollama_temperature,
        },
    }

    try:
        timeout_sec = float(getattr(settings, "ollama_timeout_sec", 300))
        timeout = httpx.Timeout(
            timeout=timeout_sec,
            connect=10.0,
            read=timeout_sec,
            write=60.0,
            pool=60.0,
        )

        with httpx.Client(timeout=timeout) as client:
            last_exc: Exception | None = None
            for attempt in range(2):
                try:
                    resp = client.post(url, json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                    last_exc = None
                    break
                except httpx.ReadTimeout as e:
                    last_exc = e
                    # First call after pulling a model can take a while while the model loads.
                    if attempt == 0:
                        logger.warning("Ollama request timed out; retrying once...")
                        continue
                    raise

            if last_exc is not None:
                raise last_exc
    except httpx.ConnectError as e:
        raise RuntimeError(
            "Ollama is not reachable yet. Wait a few seconds, then retry. "
            "(Tip: run `docker compose exec ollama ollama pull <model>` once.)"
        ) from e
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404 and "model" in e.response.text.lower():
            raise RuntimeError(
                "Ollama model not found.\n"
                f"Configured OLLAMA_MODEL={settings.ollama_model}\n\n"
                f"Fix: run `ollama pull {settings.ollama_model}` (or set OLLAMA_MODEL to an installed model)."
            ) from e
        raise RuntimeError(f"Ollama error: HTTP {e.response.status_code}: {e.response.text}") from e
    except Exception as e:
        raise RuntimeError(f"Ollama request failed: {e}") from e

    text = (data.get("response") or "").strip()
    if not text:
        raise RuntimeError("Ollama returned an empty response")

    return LlmResult(text=text)


def generate_with_openai_compatible(prompt: str) -> LlmResult:
    if not settings.openai_base_url.strip():
        raise RuntimeError("OPENAI_BASE_URL is required when LLM_PROVIDER=openai_compatible")
    if not settings.openai_api_key.strip():
        raise RuntimeError("OPENAI_API_KEY is required when LLM_PROVIDER=openai_compatible")
    if not settings.openai_model.strip():
        raise RuntimeError("OPENAI_MODEL is required when LLM_PROVIDER=openai_compatible")

    base = settings.openai_base_url.rstrip("/")
    url = f"{base}/chat/completions"
    payload = {
        "model": settings.openai_model,
        "messages": [
            {"role": "system", "content": "You are a careful enterprise document assistant."},
            {"role": "user", "content": prompt},
        ],
        "temperature": settings.ollama_temperature,
        "max_tokens": settings.ollama_num_predict,
    }

    timeout_sec = float(getattr(settings, "ollama_timeout_sec", 300))
    timeout = httpx.Timeout(timeout=timeout_sec, connect=10.0, read=timeout_sec, write=60.0, pool=60.0)

    headers = {
        "Authorization": f"Bearer {settings.openai_api_key}",
        "Content-Type": "application/json",
    }

    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as e:
        raise RuntimeError(f"LLM API error: HTTP {e.response.status_code}: {e.response.text}") from e
    except Exception as e:
        raise RuntimeError(f"LLM API request failed: {e}") from e

    try:
        text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
        text = (text or "").strip()
    except Exception as e:
        raise RuntimeError(f"LLM API returned unexpected response: {e}") from e

    if not text:
        raise RuntimeError("LLM API returned an empty response")

    return LlmResult(text=text)


def generate(prompt: str) -> LlmResult:
    provider = (settings.llm_provider or "ollama").strip().lower()
    if provider == "ollama":
        return generate_with_ollama(prompt)
    if provider in {"openai", "openai_compatible", "groq"}:
        return generate_with_openai_compatible(prompt)
    raise RuntimeError(f"Unknown LLM_PROVIDER: {settings.llm_provider}")
