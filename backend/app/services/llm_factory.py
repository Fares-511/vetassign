"""Unified 100% Free Cloud LLM Factory (Google Gemini + Groq Cloud fallback)."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Optional, Protocol, Type, TypeVar

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel
from tenacity import AsyncRetrying, retry_if_exception, stop_after_attempt, wait_exponential

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

TModel = TypeVar("TModel", bound=BaseModel)


class LLMConfigurationError(RuntimeError):
    """Raised when no free cloud LLM API key is configured."""


class LLMInvocationError(RuntimeError):
    """Raised when all configured cloud LLM providers fail after retries."""


class LLMTextClientProtocol(Protocol):
    """Protocol implemented by LLMFactory and test-only mock clients."""

    async def ainvoke_text(
        self, system_prompt: str, user_prompt: str, temperature: float = 0.3
    ) -> str: ...

    async def ainvoke_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_model: Optional[Type[TModel]] = None,
        temperature: float = 0.2,
    ) -> Any: ...


_LLM_UNICODE_CLEAN_MAP = str.maketrans(
    {
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2212": "-",
        "\ufe63": "-",
        "\uff0d": "-",
        "\u202f": " ",
        "\u00a0": " ",
        "\u2009": " ",
        "\u2007": " ",
        "\u200b": "",
        "\u200c": "",
        "\u200d": "",
        "\ufeff": "",
    }
)


def extract_message_text(content: Any) -> str:
    """Safely normalize plain strings or Gemini 2.5 / reasoning multipart blocks to str."""
    if content is None:
        return ""
    if isinstance(content, str):
        cleaned = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL | re.IGNORECASE)
        return cleaned.translate(_LLM_UNICODE_CLEAN_MAP).strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                # Skip Gemini 2.5 / reasoning thinking blocks; keep actual text output
                if item.get("type") in {"thinking", "reasoning"}:
                    continue
                if "text" in item and isinstance(item["text"], str):
                    parts.append(item["text"])
        joined = "\n".join(p for p in parts if p)
        cleaned = re.sub(r"<think>.*?</think>", "", joined, flags=re.DOTALL | re.IGNORECASE)
        return cleaned.translate(_LLM_UNICODE_CLEAN_MAP).strip()
    return str(content).translate(_LLM_UNICODE_CLEAN_MAP).strip()


def _is_retryable_exception(exc: BaseException) -> bool:
    """Identify transient rate-limit, timeout, and network errors suitable for backoff."""
    if isinstance(exc, LLMConfigurationError):
        return False
    msg = str(exc).lower()
    non_retryable_markers = (
        "api_key_invalid",
        "invalid api key",
        "authenticationerror",
        "permission_denied",
        "unauthorized",
        "model_not_found",
        "model_decommissioned",
    )
    if any(marker in msg for marker in non_retryable_markers):
        return False
    return True


def strip_markdown_fences(raw_text: str) -> str:
    """Remove leading/trailing markdown code fences around JSON output."""
    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return text


def parse_json_payload(raw_text: str) -> Any:
    """Robustly extract and parse JSON object or array from LLM response text."""
    cleaned = strip_markdown_fences(raw_text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Try locating outermost JSON object or array
    obj_start = cleaned.find("{")
    obj_end = cleaned.rfind("}")
    arr_start = cleaned.find("[")
    arr_end = cleaned.rfind("]")

    candidates: list[str] = []
    if obj_start != -1 and obj_end > obj_start:
        candidates.append(cleaned[obj_start : obj_end + 1])
    if arr_start != -1 and arr_end > arr_start:
        candidates.append(cleaned[arr_start : arr_end + 1])

    # Sort by earliest appearance
    candidates.sort(key=lambda c: cleaned.find(c))
    for candidate in candidates:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue

    raise ValueError(f"Could not parse valid JSON from model response: {cleaned[:280]}")


class LLMFactory:
    """Free-tier cloud LLM client with Gemini primary, Groq fallback, and tenacity backoff."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        override_client: Optional[LLMTextClientProtocol] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.override_client = override_client

    def get_provider_order(self) -> list[str]:
        """Return configured providers ordered by primary preference."""
        return self.settings.active_providers

    def _build_chat_model(
        self, provider: str, temperature: float, model_override: Optional[str] = None
    ) -> Any:
        if provider == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI

            if not self.settings.has_gemini:
                raise LLMConfigurationError("GEMINI_API_KEY is not configured.")
            return ChatGoogleGenerativeAI(
                model=model_override or self.settings.GEMINI_MODEL,
                api_key=self.settings.effective_gemini_key,
                temperature=temperature,
                max_retries=0,
                timeout=60,
            )

        if provider == "groq":
            from langchain_groq import ChatGroq

            if not self.settings.has_groq:
                raise LLMConfigurationError("GROQ_API_KEY is not configured.")
            return ChatGroq(
                model=model_override or self.settings.GROQ_MODEL,
                api_key=self.settings.effective_groq_key,
                temperature=temperature,
                max_retries=0,
                timeout=60,
            )

        raise LLMConfigurationError(f"Unsupported cloud LLM provider: {provider}")

    async def _invoke_provider_with_retry(
        self, provider: str, system_prompt: str, user_prompt: str, temperature: float
    ) -> str:
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
        candidate_models = (
            list(
                dict.fromkeys(
                    [
                        self.settings.GROQ_MODEL,
                        "openai/gpt-oss-120b",
                        "qwen/qwen3.8-27b",
                        "openai/gpt-oss-20b",
                    ]
                )
            )
            if provider == "groq"
            else [self.settings.GEMINI_MODEL]
        )

        last_err: Optional[Exception] = None
        for model_name in candidate_models:
            model = self._build_chat_model(provider, temperature, model_override=model_name)
            try:
                async for attempt in AsyncRetrying(
                    stop=stop_after_attempt(3),
                    wait=wait_exponential(multiplier=1.5, min=2, max=16),
                    retry=retry_if_exception(_is_retryable_exception),
                    reraise=True,
                ):
                    with attempt:
                        response = await model.ainvoke(messages)
                        text = extract_message_text(getattr(response, "content", response))
                        if not text:
                            raise RuntimeError(f"Empty response returned by {provider}/{model_name}")
                        return text
            except Exception as exc:
                last_err = exc
                err_low = str(exc).lower()
                if any(
                    k in err_low
                    for k in ("api_key_invalid", "invalid api key", "authenticationerror", "unauthorized")
                ):
                    raise
                logger.warning(
                    "Model %s on provider %s failed (%s); trying next fallback if available.",
                    model_name,
                    provider,
                    exc,
                )

        assert last_err is not None
        raise last_err

    async def ainvoke_text(
        self, system_prompt: str, user_prompt: str, temperature: float = 0.3
    ) -> str:
        """Invoke primary free cloud LLM with exponential backoff and fallback."""
        if self.override_client is not None:
            return await self.override_client.ainvoke_text(
                system_prompt, user_prompt, temperature=temperature
            )

        providers = self.get_provider_order()
        if not providers:
            raise LLMConfigurationError(
                "No free cloud LLM API key configured. Set GEMINI_API_KEY or GROQ_API_KEY in backend/.env"
            )

        errors: list[str] = []
        for idx, provider in enumerate(providers):
            try:
                return await self._invoke_provider_with_retry(
                    provider, system_prompt, user_prompt, temperature
                )
            except Exception as exc:
                err_msg = f"{provider}: {type(exc).__name__}: {exc}"
                errors.append(err_msg)
                if idx + 1 < len(providers):
                    logger.warning(
                        "Primary cloud LLM provider %s failed (%s). Falling back to %s.",
                        provider,
                        exc,
                        providers[idx + 1],
                    )
                else:
                    logger.error("All cloud LLM providers failed: %s", " | ".join(errors))

        raise LLMInvocationError("All cloud LLM providers failed: " + " | ".join(errors))

    async def ainvoke_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_model: Optional[Type[TModel]] = None,
        temperature: float = 0.2,
    ) -> Any:
        """Invoke cloud LLM expecting structured JSON, with one automatic repair retry."""
        if self.override_client is not None:
            return await self.override_client.ainvoke_json(
                system_prompt,
                user_prompt,
                schema_model=schema_model,
                temperature=temperature,
            )

        raw = await self.ainvoke_text(system_prompt, user_prompt, temperature=temperature)
        try:
            parsed = parse_json_payload(raw)
            if schema_model is not None:
                return schema_model.model_validate(parsed)
            return parsed
        except Exception as first_err:
            logger.warning("Initial JSON parse failed (%s); requesting JSON repair pass.", first_err)
            repair_prompt = (
                "Your previous output could not be parsed as valid JSON.\n"
                f"Error: {first_err}\n\n"
                "Return ONLY raw valid JSON matching the exact schema requested, with no markdown fences "
                "or commentary.\n\n"
                f"Original faulty response:\n{raw[:3000]}"
            )
            repaired = await self.ainvoke_text(
                "You are a strict JSON serializer. Output only valid JSON.",
                repair_prompt,
                temperature=0.0,
            )
            parsed = parse_json_payload(repaired)
            if schema_model is not None:
                return schema_model.model_validate(parsed)
            return parsed
