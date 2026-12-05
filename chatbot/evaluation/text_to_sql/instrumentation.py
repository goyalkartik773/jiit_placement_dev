"""Runtime capture of the production Text-to-SQL pipeline.

The evaluation must observe what the *production* service does — the same
gates, the same grounding, the same validator — without copying (and thereby
drifting from) :mod:`text_to_sql.service`. This module therefore wraps the
service's already-imported collaborators at runtime for the duration of one
``generate_preview`` call and records the intermediates:

* the ``StructuredQueryContext`` produced by ``QueryRouter.process_query``
  (intent, resolved session/schema, ambiguity, refusal, retrieval plan),
* the grounded ``SchemaContext`` (tables, rules, join paths, missing facts),
* the unvalidated ``SqlDraft`` (status, SQL, notes, clarification),
* the validator's ``errors`` and ``SqlUsage``.

Nothing is modified in the production package: the wrappers delegate to the
original callables and are restored when the context manager exits. No SQL is
executed anywhere in this module.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, List

import jiit_chatbot.text_to_sql.service as service_module


@dataclass
class PipelineCapture:
    """Intermediates observed during one ``generate_preview`` call."""

    query_ctx: Any = None
    schema_ctx: Any = None
    draft: Any = None
    validation_called: bool = False
    validation_errors: List[str] = field(default_factory=list)
    usage_tables: List[str] = field(default_factory=list)
    usage_columns: List[str] = field(default_factory=list)
    router_ms: float = 0.0
    schema_ms: float = 0.0
    generation_ms: float = 0.0
    validation_ms: float = 0.0


class capture_pipeline:
    """Context manager that records pipeline intermediates for one call.

    Usage::

        with capture_pipeline(service) as cap:
            preview = service.generate_preview(question, ...)
        cap.query_ctx, cap.draft, cap.validation_errors
    """

    def __init__(self, service: Any) -> None:
        self.service = service
        self.capture = PipelineCapture()
        self._originals: List[tuple] = []

    # -- plumbing ----------------------------------------------------------
    def _patch_module(self, name: str, wrapper: Any) -> None:
        original = getattr(service_module, name)
        self._originals.append((service_module, name, original))
        setattr(service_module, name, wrapper)

    def _patch_router(self) -> None:
        router = self.service.router
        original = router.process_query
        self._originals.append((router, "process_query", original))
        capture = self.capture

        def wrapped(question: str, *args: Any, **kwargs: Any) -> Any:
            started = time.perf_counter()
            ctx = original(question, *args, **kwargs)
            capture.router_ms = (time.perf_counter() - started) * 1000.0
            capture.query_ctx = ctx
            return ctx

        router.process_query = wrapped  # type: ignore[assignment]

    def __enter__(self) -> PipelineCapture:
        capture = self.capture
        self._patch_router()

        original_schema = service_module.build_schema_context

        def schema_wrapper(query_ctx: Any, *args: Any, **kwargs: Any) -> Any:
            started = time.perf_counter()
            schema_ctx = original_schema(query_ctx, *args, **kwargs)
            capture.schema_ms = (time.perf_counter() - started) * 1000.0
            capture.schema_ctx = schema_ctx
            return schema_ctx

        self._patch_module("build_schema_context", schema_wrapper)

        original_generate = service_module.generate_sql

        def generate_wrapper(question: str, schema_ctx: Any, llm: Any, **kwargs: Any) -> Any:
            started = time.perf_counter()
            draft = original_generate(question, schema_ctx, llm, **kwargs)
            capture.generation_ms = (time.perf_counter() - started) * 1000.0
            capture.draft = draft
            return draft

        self._patch_module("generate_sql", generate_wrapper)

        original_validate = service_module.validate_sql

        def validate_wrapper(sql: str, schema_ctx: Any) -> Any:
            started = time.perf_counter()
            errors, usage = original_validate(sql, schema_ctx)
            capture.validation_ms = (time.perf_counter() - started) * 1000.0
            capture.validation_called = True
            capture.validation_errors = list(errors)
            capture.usage_tables = list(usage.tables)
            capture.usage_columns = list(usage.columns)
            return errors, usage

        self._patch_module("validate_sql", validate_wrapper)
        return capture

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        for obj, name, original in reversed(self._originals):
            setattr(obj, name, original)
        self._originals.clear()
