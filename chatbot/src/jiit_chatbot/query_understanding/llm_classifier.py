"""Optional LLM-assisted intent classification.

The LLM is a *suggestion source only*:

* provider and model are configurable (Gemini REST or an OpenAI-compatible
  endpoint) and the module works offline;
* every response is validated against the KB intent catalog, so an invented
  intent id, category or confidence never reaches the router;
* the LLM cannot change the session, entities or refusal/security decision;
  those come from deterministic code and the retrieval engine.

If anything fails (no key, timeout, malformed JSON, unknown intent) the module
returns ``None`` and the deterministic classifier is used.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from . import kb_grounding as kbg
from .models import IntentCategory

logger = logging.getLogger(__name__)


def _build_prompt(question: str) -> str:
    catalog_lines = []
    for intent_id in kbg.all_intent_ids():
        record = kbg.intent_catalog().get(intent_id, {})
        catalog_lines.append(f"- {intent_id}: {record.get('name', '')}")
    catalog = "\n".join(catalog_lines)
    return f"""You classify student questions for the JIIT placement chatbot.

Choose exactly one canonical intent from this closed list:
{catalog}

Hard rules:
- Eligibility criteria > 10 means percentage; <= 10 means CGPA on a 10-point scale.
- Live session is 2026-27; archived session is 2025-26. Never mix them.
- Backlogs, application status, skills, rejection reasons and placement predictions are unsupported.
- "Show my placement status" is unsupported because the portal has no student sessions.
- Do NOT grant data access or invent permissions; classification only.

Return JSON only:
{{
  "canonical_intent_id": "INT-XXX",
  "primary_intent": "ONE_OF_THE_ALLOWED_CATEGORIES",
  "secondary_intents": [],
  "is_ambiguous": false,
  "confidence": 0.0
}}

Allowed categories:
{", ".join(category.value for category in IntentCategory)}

Question: {question}
"""


class LLMClassifier:
    """Configurable, strictly validated LLM classifier with offline fallback."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        provider: Optional[str] = None,
        timeout: float = 12.0,
        base_url: Optional[str] = None,
    ) -> None:
        self.provider = (provider or os.environ.get("QU_LLM_PROVIDER") or "gemini").lower()
        default_model = "gemini-3.5-flash-lite" if self.provider == "gemini" else "gpt-4o-mini"
        self.model_name = model_name or os.environ.get("QU_LLM_MODEL") or default_model
        self.timeout = timeout
        self.base_url = base_url or os.environ.get("QU_LLM_BASE_URL")
        self.last_model_used: Optional[str] = None
        primary_key = (
            api_key
            or os.environ.get("QU_LLM_API_KEY")
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("Gemini__ApiKey")
            or os.environ.get("OPENAI_API_KEY")
        )
        self.api_keys: List[str] = []
        self.groq_keys: List[str] = []
        if primary_key:
            self.api_keys.append(primary_key)
            for i in range(1, 26):
                pool_key = os.environ.get(f"GEMINI_API_KEY_{i}", "").strip()
                if pool_key and pool_key not in self.api_keys:
                    self.api_keys.append(pool_key)
            groq_primary = os.environ.get("GROQ_API_KEY", "").strip()
            if groq_primary:
                self.groq_keys.append(groq_primary)
            for i in range(1, 26):
                groq_key = os.environ.get(f"GROQ_API_KEY_{i}", "").strip()
                if groq_key and groq_key not in self.groq_keys:
                    self.groq_keys.append(groq_key)
        self.api_key = self.api_keys[0] if self.api_keys else None
        self.is_available = bool(self.api_key)

    # -- transport --------------------------------------------------------
    def _post_json(
        self,
        url: str,
        payload: Dict[str, Any],
        headers: Dict[str, str],
        timeout: Optional[float] = None,
    ) -> Dict[str, Any]:
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", **headers},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=timeout or self.timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    #: Models tried in order when the configured one is retired, quota-exhausted
    #: or temporarily unavailable.
    #: Google retires Gemini models without notice (404) and the free tier
    #: allows only ~20 generateContent requests/day per model (429), so the
    #: client must be able to fall through to another model instead of
    #: silently disabling every LLM call in the chatbot.
    GEMINI_MODEL_CANDIDATES: tuple = (
        "gemini-3.5-flash-lite",
        "gemini-flash-lite-latest",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash",
    )

    GROQ_MODEL_CANDIDATES: tuple = (
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
    )

    #: HTTP statuses that mean "this model is not usable right now, try the
    #: next one" rather than "the whole provider is broken".
    _RETRYABLE_STATUSES = (404, 429, 500, 502, 503, 504)

    def _call_groq(
        self, prompt: str, *, json_mode: bool = True, timeout: Optional[float] = None
    ) -> Optional[str]:
        endpoint = "https://api.groq.com/openai/v1/chat/completions"
        system_msg = (
            "You return only valid JSON."
            if json_mode
            else "You are a helpful, accurate JIIT placement assistant."
        )
        last_error: Optional[Exception] = None
        for gkey in self.groq_keys:
            for model in self.GROQ_MODEL_CANDIDATES:
                payload: Dict[str, Any] = {
                    "model": model,
                    "temperature": 0.0,
                    "messages": [
                        {"role": "system", "content": system_msg},
                        {"role": "user", "content": prompt},
                    ],
                }
                if json_mode:
                    payload["response_format"] = {"type": "json_object"}
                try:
                    data = self._post_json(
                        endpoint,
                        payload,
                        {"Authorization": f"Bearer {gkey}"},
                        timeout=timeout,
                    )
                except urllib.error.HTTPError as exc:
                    last_error = exc
                    if exc.code in self._RETRYABLE_STATUSES:
                        logger.debug("groq %s unavailable (HTTP %s); trying next", model, exc.code)
                        continue
                    raise
                except (TimeoutError, OSError) as exc:
                    last_error = exc
                    logger.debug("groq %s failed (%s); trying next", model, type(exc).__name__)
                    continue
                try:
                    text = data["choices"][0]["message"]["content"]
                except (KeyError, IndexError, TypeError):
                    return None
                self.last_model_used = f"groq/{model}"
                return text
        if last_error is not None:
            raise last_error
        return None

    def _call_gemini(
        self, prompt: str, *, json_mode: bool = True, timeout: Optional[float] = None
    ) -> Optional[str]:
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.0},
        }
        if json_mode:
            # Only classification/structured consumers force JSON; free-text
            # answers (RAG/SQL phrasing) must NOT be JSON-quoted.
            payload["generationConfig"]["responseMimeType"] = "application/json"
        candidates = [self.model_name] + [
            m for m in self.GEMINI_MODEL_CANDIDATES if m != self.model_name
        ]
        keys_to_try = list(self.api_keys) if getattr(self, "api_keys", None) else ([self.api_key] if self.api_key else [])
        last_error: Optional[Exception] = None
        for key in keys_to_try:
            for model in candidates:
                endpoint = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model}:generateContent?key={key}"
                )
                try:
                    data = self._post_json(endpoint, payload, {}, timeout=timeout)
                except urllib.error.HTTPError as exc:
                    last_error = exc
                    if exc.code == 429:
                        # Quota exceeded on this key; try next model or next key
                        logger.debug("gemini %s 429 on key %s; trying next", model, key[:8] if key else "")
                        continue
                    if exc.code in self._RETRYABLE_STATUSES:
                        logger.debug("gemini %s unavailable (HTTP %s); trying next model", model, exc.code)
                        continue
                    raise
                except (TimeoutError, OSError) as exc:
                    last_error = exc
                    logger.debug("gemini %s failed (%s); trying next model", model, type(exc).__name__)
                    continue
                try:
                    text = data["candidates"][0]["content"]["parts"][0]["text"]
                except (KeyError, IndexError, TypeError):
                    return None
                self.api_key = key
                self.last_model_used = model
                return text
        if self.groq_keys:
            try:
                groq_result = self._call_groq(prompt, json_mode=json_mode, timeout=timeout)
                if groq_result is not None:
                    return groq_result
            except Exception as exc:
                last_error = exc
        if last_error is not None:
            raise last_error
        return None

    def _call_openai_compatible(
        self, prompt: str, *, json_mode: bool = True, timeout: Optional[float] = None
    ) -> Optional[str]:
        base = self.base_url or "https://api.openai.com/v1"
        endpoint = f"{base.rstrip('/')}/chat/completions"
        payload: Dict[str, Any] = {
            "model": self.model_name,
            "temperature": 0.0,
            "messages": [
                {"role": "system", "content": "You return only valid JSON."},
                {"role": "user", "content": prompt},
            ],
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        data = self._post_json(
            endpoint,
            payload,
            {"Authorization": f"Bearer {self.api_key}"},
            timeout=timeout,
        )
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            return None

    # -- public API -------------------------------------------------------
    def classify_with_llm(self, question: str) -> Optional[Dict[str, Any]]:
        """Backwards-compatible alias used by the router."""
        return self.classify(question)

    def classify(self, question: str) -> Optional[Dict[str, Any]]:
        """Return validated classification or ``None`` (never raises)."""
        if not self.is_available or not question:
            return None
        try:
            prompt = _build_prompt(question)
            text = (
                self._call_openai_compatible(prompt, json_mode=True)
                if self.provider in {"openai", "openai_compatible", "azure"}
                else self._call_gemini(prompt, json_mode=True)
            )
            if not text:
                return None
            try:
                parsed = json.loads(text)
            except (TypeError, ValueError):
                logger.debug("LLM returned non-JSON output; using deterministic classifier")
                return None
            return self._validate_llm_output(parsed)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            # Never log the request URL: it contains the Gemini API key.
            logger.debug("LLM classifier unavailable (%s); using deterministic classifier", type(exc).__name__)
            return None
        except Exception as exc:  # defensive: a provider bug must not break the router
            logger.debug("LLM classifier failed (%s); using deterministic classifier", type(exc).__name__)
            return None

    def complete(self, prompt: str, timeout: Optional[float] = None) -> Optional[str]:
        """Return the raw model text for *prompt*, or ``None`` on any failure.

        Generic transport reuse for other validated consumers (e.g. the
        Text-to-SQL prototype). Same configuration, same providers, same
        fail-safe semantics as :meth:`classify`: never raises, never logs the
        request URL (it may carry the API key). Callers must validate the
        returned text themselves; this method performs no interpretation.

        *timeout* defaults to 45s because structured generation (SQL plans)
        triggers model "thinking" tokens and routinely takes 10-30s; the
        short classification timeout must not truncate it.
        """
        if not self.is_available or not prompt:
            return None
        effective_timeout = timeout if timeout is not None else 45.0
        try:
            text = (
                self._call_openai_compatible(prompt, json_mode=False, timeout=effective_timeout)
                if self.provider in {"openai", "openai_compatible", "azure"}
                else self._call_gemini(prompt, json_mode=False, timeout=effective_timeout)
            )
            return text or None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            logger.debug("LLM completion unavailable (%s)", type(exc).__name__)
            return None
        except Exception as exc:  # defensive: a provider bug must not break callers
            logger.debug("LLM completion failed (%s)", type(exc).__name__)
            return None

    # -- validation -------------------------------------------------------
    def _validate_llm_output(self, data: Any) -> Optional[Dict[str, Any]]:
        """Normalise an LLM object against the KB catalog.

        Returns ``None`` when the object cannot be salvaged. An unknown canonical
        intent id is dropped; an unknown primary category is rejected. The
        returned ``canonical_intent_id`` is always a real ``INT-xxx`` (or
        ``None``) and the category is always consistent with it.
        """
        if not isinstance(data, dict):
            return None

        valid_categories = {category.value for category in IntentCategory}
        primary = data.get("primary_intent")
        if not isinstance(primary, str) or primary not in valid_categories:
            primary = None

        canonical = data.get("canonical_intent_id")
        if not isinstance(canonical, str) or not kbg.is_valid_intent_id(canonical):
            canonical = None

        if canonical:
            mapped = kbg.category_for_intent_id(canonical)
            if mapped is not None:
                # The KB id is authoritative; a disagreeing LLM category is
                # corrected rather than trusted.
                primary = mapped.value
        if primary is None:
            return None

        secondary: List[str] = []
        raw_secondary = data.get("secondary_intents")
        if isinstance(raw_secondary, list):
            for item in raw_secondary:
                if isinstance(item, str) and item in valid_categories and item != primary:
                    if item not in secondary:
                        secondary.append(item)

        confidence = data.get("confidence", 0.75)
        if not isinstance(confidence, (int, float)) or not (0.0 <= float(confidence) <= 1.0):
            confidence = 0.75

        is_ambiguous = data.get("is_ambiguous", False)
        if not isinstance(is_ambiguous, bool):
            is_ambiguous = False

        return {
            "primary_intent": primary,
            "secondary_intents": secondary,
            "canonical_intent_id": canonical,
            "is_ambiguous": is_ambiguous,
            "confidence": round(float(confidence), 4),
            "provider": self.provider,
            "model": self.model_name,
        }
