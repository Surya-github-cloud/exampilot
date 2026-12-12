"""Asynchronous Gemini calls with user-readable errors."""
import asyncio
import logging

import httpx2
from google import genai
from google.genai import errors, types

log = logging.getLogger(__name__)


class AIError(Exception):
    """A request problem with a message that is safe to show the user."""


def _friendly(error: errors.APIError) -> str:
    code, message = error.code, str(error.message or "")
    if code in (401, 403) or "api key" in message.lower():
        return "Gemini rejected the API key. Check it in Settings."
    if code == 404:
        return "Model not found. Choose a different model name in Settings."
    if code == 429:
        return "Gemini rate limit or quota reached. Wait a moment, or check your quota."
    if code >= 500:
        return "Gemini is temporarily unavailable. Please try again."
    return f"Gemini request failed ({code}): {message[:300]}"


async def generate(api_key: str, model: str, system: str, prompt: str, schema: dict | None = None,
                   timeout: float = 90, base_url: str | None = None) -> str:
    if not api_key:
        raise AIError("No Gemini API key. Add one in Settings.")
    options = types.HttpOptions(
        timeout=int(timeout * 1000),
        base_url=base_url,
        retry_options=types.HttpRetryOptions(attempts=3, initial_delay=1, max_delay=8),
    )
    request = types.GenerateContentConfig(
        system_instruction=system,
        response_mime_type="application/json" if schema else None,
        response_json_schema=schema,
    )
    try:
        client = genai.Client(api_key=api_key, vertexai=False, http_options=options)
        async with client.aio as aio:
            response = await asyncio.wait_for(
                aio.models.generate_content(model=model, contents=prompt, config=request),
                timeout,
            )
    except errors.APIError as exc:
        log.warning("Gemini API error %s", exc.code)
        raise AIError(_friendly(exc)) from exc
    except (TimeoutError, httpx2.TimeoutException) as exc:
        raise AIError("The request timed out. Try again or raise the timeout.") from exc
    except httpx2.HTTPError as exc:
        log.warning("Network error: %s", type(exc).__name__)
        raise AIError("Could not reach Gemini. Check your internet connection.") from exc
    text = response.text
    if not text:
        raise AIError("Gemini returned no answer (it may have been blocked by safety filters).")
    return text
