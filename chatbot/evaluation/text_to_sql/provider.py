"""Evaluation-time LLM provider: caching, key rotation, retry and metrics.

This is **evaluation infrastructure only**. It does not change the production
provider: every attempt is executed by the existing
:class:`query_understanding.llm_classifier.LLMClassifier` (same transport, same
Gemini REST/OpenAI-compatible endpoints, same fail-safe contract). This wrapper
adds what an offline-tolerant benchmark needs:

* an on-disk **response cache** keyed by the prompt hash, so a re-run with an
  unchanged prompt costs zero API calls and is bit-for-bit reproducible;
* **credential rotation** across the repository's configured Gemini keys, since
  the free tier allows only a handful of requests per key per day;
* **retry with backoff** on transient errors (429/503/timeouts);
* **failure-reason capture** — ``LLMClassifier.complete`` deliberately swallows
  every error and returns ``None``; a subclass records the reason first so the
  evaluation can distinguish *provider failure* from *empty model output*.

Nothing here executes SQL or opens a database connection.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import pathlib
import time
import urllib.error
from collections import Counter
from typing import Dict, List, Optional

from jiit_chatbot.query_understanding.llm_classifier import LLMClassifier

logger = logging.getLogger(__name__)

#: Errors that are worth retrying (transient / quota / demand).
_RETRYABLE_PREFIXES = ("HTTP 429", "HTTP 503", "HTTP 408")
_RETRYABLE_TYPES = ("TimeoutError", "URLError", "OSError", "ConnectionError")

#: Reason recorded by :class:`_RecordingClassifier` when nothing else applies.
_EMPTY = "empty_response"


class _RecordingClassifier(LLMClassifier):
    """``LLMClassifier`` that remembers *why* a call returned ``None``.

    ``complete()`` swallows every exception by design; the reason is captured
    here, before the swallow, purely so the evaluation can attribute failures.
    """

    last_error: Optional[str] = None
    last_status: Optional[int] = None

    def _post_json(self, url, payload, headers, timeout=None):  # type: ignore[override]
        # ``timeout`` must be accepted and forwarded: ``LLMClassifier`` passes
        # it on every call, and a missing keyword argument raises ``TypeError``
        # at the call site -- outside this method's try block -- which would
        # leave ``last_error`` unset and misattribute every failure to
        # "empty_response".
        try:
            result = super()._post_json(url, payload, headers, timeout=timeout)
        except urllib.error.HTTPError as exc:
            _RecordingClassifier.last_status = exc.code
            _RecordingClassifier.last_error = f"HTTP {exc.code}"
            raise
        except Exception as exc:  # noqa: BLE001 - classified below
            _RecordingClassifier.last_error = type(exc).__name__
            raise
        _RecordingClassifier.last_status = 200
        _RecordingClassifier.last_error = None
        return result


def _is_retryable(reason: Optional[str]) -> bool:
    if not reason:
        return True  # unknown -> one more try
    if reason.startswith(_RETRYABLE_PREFIXES):
        return True
    return any(reason.startswith(t) for t in _RETRYABLE_TYPES)


def load_repo_env(env_path: Optional[pathlib.Path] = None) -> Dict[str, str]:
    """Load the repository ``.env`` into ``os.environ`` without overwriting.

    The chatbot provider already reads ``Gemini__ApiKey`` / ``GEMINI_API_KEY`` /
    ``QU_LLM_*`` from the environment; this only makes those variables present
    when the evaluation runs from a clean shell. Existing values win.
    """
    # evaluation/provider.py -> parents[3] is the repository root.
    path = env_path or (pathlib.Path(__file__).resolve().parents[3] / ".env")
    loaded: Dict[str, str] = {}
    if not path.exists():
        return loaded
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if key and key not in os.environ:
            os.environ[key] = value
            loaded[key] = value
    return loaded


def collect_keys(env_path: Optional[pathlib.Path] = None) -> List[str]:
    """Return the configured Gemini credentials, de-duplicated and ordered."""
    load_repo_env(env_path)
    names = ["Gemini__ApiKey", "GEMINI_API_KEY"] + [f"GEMINI_API_KEY_{i}" for i in range(1, 13)]
    keys: List[str] = []
    for name in names:
        value = os.environ.get(name, "").strip()
        if value and value not in keys:
            keys.append(value)
    return keys


class EvaluationProvider:
    """Cached, rotating, retrying wrapper around the existing provider.

    Satisfies the production ``TextCompletionProvider`` protocol
    (``complete(prompt) -> Optional[str]``) so it can be handed straight to
    :func:`text_to_sql.sql_generator.generate_sql` and
    :class:`text_to_sql.service.TextToSqlService`.
    """

    def __init__(
        self,
        model: str = "gemini-3.1-flash-lite",
        keys: Optional[List[str]] = None,
        timeout: float = 90.0,
        max_attempts: int = 6,
        cache_path: Optional[pathlib.Path] = None,
        backoff_base: float = 2.0,
        enable_cache: bool = True,
    ) -> None:
        self.model = model
        self.timeout = timeout
        self.max_attempts = max(1, int(max_attempts))
        self.backoff_base = backoff_base
        self.enable_cache = enable_cache
        self._keys = keys if keys is not None else collect_keys()
        self._key_index = 0
        self.cache_path = cache_path or (pathlib.Path(__file__).resolve().parent / "llm_cache.json")

        self._cache: Dict[str, dict] = {}
        if self.enable_cache and self.cache_path.exists():
            try:
                self._cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                logger.warning("LLM cache unreadable; starting empty")
                self._cache = {}

        self.stats = {
            "prompts": 0,
            "cache_hits": 0,
            "live_calls": 0,
            "attempts": 0,
            "failures": Counter(),
            "latencies_ms": [],
            "keys_used": 0,
        }

    # -- provider protocol -------------------------------------------------
    @property
    def is_available(self) -> bool:
        return bool(self._keys)

    @property
    def provider(self) -> str:
        return "gemini"

    @staticmethod
    def _hash(prompt: str) -> str:
        return hashlib.sha256(prompt.encode("utf-8")).hexdigest()

    def complete(self, prompt: str) -> Optional[str]:
        """Return model text for *prompt*, or ``None``. Never raises."""
        if not self._keys or not prompt:
            return None
        self.stats["prompts"] += 1
        digest = self._hash(prompt)

        if self.enable_cache:
            hit = self._cache.get(digest)
            if hit and hit.get("text"):
                self.stats["cache_hits"] += 1
                return hit["text"]

        last_reason: Optional[str] = None
        for attempt in range(self.max_attempts):
            key = self._keys[self._key_index % len(self._keys)]
            self._key_index += 1
            if attempt == 0 or self._key_index % len(self._keys) == 0:
                self.stats["keys_used"] = max(self.stats["keys_used"], min(self._key_index, len(self._keys)))

            _RecordingClassifier.last_error = None
            classifier = _RecordingClassifier(
                api_key=key,
                model_name=self.model,
                provider="gemini",
                timeout=self.timeout,
            )
            started = time.perf_counter()
            text = classifier.complete(prompt)
            elapsed = (time.perf_counter() - started) * 1000.0

            self.stats["attempts"] += 1
            if text:
                self.stats["live_calls"] += 1
                self.stats["latencies_ms"].append(round(elapsed, 2))
                if self.enable_cache:
                    self._cache[digest] = {
                        "text": text,
                        "model": self.model,
                        "elapsed_ms": round(elapsed, 2),
                        "cached_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    }
                    self._persist()
                return text

            last_reason = _RecordingClassifier.last_error or _EMPTY
            self.stats["failures"][last_reason] += 1
            if not _is_retryable(last_reason):
                break
            if attempt + 1 < self.max_attempts:
                time.sleep(min(self.backoff_base * (attempt + 1), 30.0))

        logger.debug("evaluation provider gave up: %s", last_reason)
        return None

    # -- persistence -------------------------------------------------------
    def _persist(self) -> None:
        if not self.enable_cache:
            return
        try:
            tmp = self.cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._cache, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.cache_path)
        except OSError as exc:  # cache is an optimisation, never a failure
            logger.debug("cache write failed: %s", type(exc).__name__)

    # -- reporting ---------------------------------------------------------
    def summary(self) -> Dict[str, object]:
        latencies = sorted(self.stats["latencies_ms"])

        def pct(p: float) -> float:
            if not latencies:
                return 0.0
            idx = max(0, min(len(latencies) - 1, int(round(p / 100.0 * (len(latencies) - 1)))))
            return latencies[idx]

        return {
            "model": self.model,
            "keys_available": len(self._keys),
            "prompts": self.stats["prompts"],
            "cache_hits": self.stats["cache_hits"],
            "live_calls": self.stats["live_calls"],
            "attempts": self.stats["attempts"],
            "failures": dict(self.stats["failures"]),
            "generation_latency_ms": {
                "avg": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
                "p50": round(pct(50), 2),
                "p95": round(pct(95), 2),
                "max": round(max(latencies), 2) if latencies else 0.0,
                "n": len(latencies),
            },
        }
