"""Unit tests for the Text-to-SQL prototype.

No database, no network and no LLM key are required:

* grounding and session enforcement run against the static knowledge base;
* validation runs against hand-written SQL;
* generation and orchestration use a stub LLM provider.

The tests also pin the prototype's hard guarantee: **no SQL is ever
executed** — ``SqlPreviewResult.executed`` is always ``False`` and the only
execution entry point (:func:`jiit_chatbot.text_to_sql.service.execute_sql`) always raises.
"""

import json
import unittest
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "chatbot" / "src"))

from jiit_chatbot.text_to_sql import (  # noqa: E402
    EXECUTION_DISABLED,
    SqlGenerationStatus,
    SqlPreviewResult,
    TextToSqlService,
    execute_sql,
    validate_sql_preview,
)
from jiit_chatbot.text_to_sql import access_boundary  # noqa: E402
from jiit_chatbot.text_to_sql import schema_grounding  # noqa: E402
from jiit_chatbot.text_to_sql.sql_validator import validate_sql  # noqa: E402
from jiit_chatbot.text_to_sql.models import (  # noqa: E402
    SENSITIVITY_AGGREGATE_ONLY,
    SENSITIVITY_FORBIDDEN,
    SENSITIVITY_RESTRICTED,
    SENSITIVITY_SAFE,
)
from jiit_chatbot.query_understanding.router import QueryRouter  # noqa: E402


# ---------------------------------------------------------------------------
# Stubs
# ---------------------------------------------------------------------------


class StubLLM:
    """Returns a canned JSON draft; records the prompts it received."""

    def __init__(self, payload):
        self.payload = payload
        self.prompts = []

    @property
    def is_available(self):
        return True

    def complete(self, prompt):
        self.prompts.append(prompt)
        if isinstance(self.payload, str):
            return self.payload
        return json.dumps(self.payload)


def _good_payload(**overrides):
    payload = {
        "status": "generated",
        "sql": "SELECT COUNT(*) AS cnt FROM public.jobs WHERE status = 'Active'",
        "tables_used": ["public.jobs"],
        "columns_used": ["public.jobs.status"],
        "assumptions": [],
        "missing_context": [],
        "requires_clarification": False,
        "clarification_question": None,
        "explanation": "There are active jobs.",
    }
    payload.update(overrides)
    return payload


def _ctx(question, frontend_session=None):
    return QueryRouter().process_query(
        question, frontend_session=frontend_session, execute_retrieval=False
    )


# ---------------------------------------------------------------------------
# Contract validation
# ---------------------------------------------------------------------------


class TestSqlPreviewContract(unittest.TestCase):
    def test_valid_generated_payload(self):
        payload = _good_payload(session="2026-27", schema="public")
        payload.update({"validation_errors": [], "grounding_notes": [], "executed": False})
        self.assertEqual(validate_sql_preview(payload), [])

    def test_invalid_status_rejected(self):
        payload = _good_payload(status="nope")
        self.assertTrue(any("invalid status" in e for e in validate_sql_preview(payload)))

    def test_generated_requires_sql(self):
        payload = _good_payload(sql=None)
        errors = validate_sql_preview(payload)
        self.assertTrue(any("requires a non-empty sql string" in e for e in errors))

    def test_generated_requires_executed_false(self):
        payload = _good_payload(executed=True)
        errors = validate_sql_preview(payload)
        self.assertTrue(any("executed must be false" in e for e in errors))

    def test_non_generated_needs_no_sql(self):
        payload = {
            "status": "clarification_required",
            "sql": None,
            "tables_used": [],
            "columns_used": [],
            "session": "2026-27",
            "schema": "public",
            "requires_clarification": True,
            "clarification_question": "Which session?",
            "explanation": "need info",
            "validation_errors": [],
            "grounding_notes": [],
            "executed": False,
        }
        self.assertEqual(validate_sql_preview(payload), [])

    def test_result_serialises_executed_false(self):
        result = SqlPreviewResult(status=SqlGenerationStatus.UNSUPPORTED)
        self.assertIs(result.to_dict()["executed"], False)
        self.assertEqual(result.to_dict()["status"], "unsupported")


# ---------------------------------------------------------------------------
# Access boundary / sensitivity
# ---------------------------------------------------------------------------


class TestAccessBoundary(unittest.TestCase):
    def test_guaranteed_tables_allowed(self):
        allowed = access_boundary.allowed_tables("public")
        self.assertIn("public.jobs", allowed)
        self.assertIn("public.companies", allowed)
        self.assertTrue(allowed["public.jobs"])  # provenance labels present

    def test_prohibited_tables_blocked(self):
        self.assertEqual(access_boundary.classify_table("public.emailextractions"), "prohibited")
        self.assertEqual(access_boundary.classify_table("public.admin_users"), "prohibited")
        self.assertEqual(access_boundary.classify_table("app_test.some_table"), "prohibited")
        self.assertEqual(access_boundary.classify_table("pg_catalog.pg_class"), "prohibited")

    def test_unknown_table_is_not_allowed(self):
        self.assertEqual(access_boundary.classify_table("public.not_a_table"), "unknown")
        self.assertFalse(access_boundary.authorized_table("public.not_a_table", "public"))

    def test_admin_intent_does_not_widen_boundary(self):
        # INT-033..035 are refusals; their tables must not be readable.
        admin_tables = access_boundary.allowed_tables("public")
        self.assertNotIn("public.studentplacements", admin_tables)

    def test_credential_column_forbidden(self):
        for name in ("password", "api_key", "secret_token", "jwt_token"):
            self.assertEqual(
                access_boundary.classify_column("public.t", name, "none"),
                SENSITIVITY_FORBIDDEN,
                name,
            )

    def test_identity_column_aggregate_only(self):
        for table, name in (
            ("public.job_placed_students", "student_roll_no"),
            ("public.student_branch_campus", "student_name"),
            ("public.student_branch_campus", "roll_no"),
        ):
            self.assertEqual(
                access_boundary.classify_column(table, name, "high"),
                SENSITIVITY_AGGREGATE_ONLY,
                f"{table}.{name}",
            )

    def test_high_pii_column_restricted(self):
        self.assertEqual(
            access_boundary.classify_column("public.offers", "salary", "high"),
            SENSITIVITY_RESTRICTED,
        )

    def test_safe_column(self):
        self.assertEqual(access_boundary.classify_column("public.jobs", "status", "none"), SENSITIVITY_SAFE)
        self.assertEqual(
            access_boundary.classify_column("public.companies", "name", "none"), SENSITIVITY_SAFE
        )

    def test_documented_join_functions(self):
        # JP-04's normaliser must be callable; admin-only helpers must not.
        join_functions = access_boundary.documented_join_functions()
        self.assertIn("fn_norm_company_v1", join_functions)
        self.assertNotIn("fn_api_select_jobs_v1", join_functions)


# ---------------------------------------------------------------------------
# Schema grounding
# ---------------------------------------------------------------------------


class TestSchemaGrounding(unittest.TestCase):
    def setUp(self):
        self.ctx = _ctx("How many active jobs are there?", "2026-27")
        self.schema_ctx = schema_grounding.build_schema_context(self.ctx)

    def test_session_and_schema_come_from_resolver(self):
        self.assertEqual(self.schema_ctx.schema, "public")
        self.assertEqual(self.schema_ctx.session, "2026-27")

    def test_tables_are_grounded_and_authorized(self):
        self.assertIn("public.jobs", self.schema_ctx.table_names)
        self.assertTrue(self.schema_ctx.tables)
        for table in self.schema_ctx.tables:
            self.assertIn(table.name, access_boundary.allowed_tables("public"))

    def test_columns_carry_provenance(self):
        for table in self.schema_ctx.tables:
            for column in table.columns:
                self.assertTrue(column.provenance, f"{table.name}.{column.name} has no provenance")

    def test_relationships_and_join_paths_documented(self):
        self.assertTrue(self.schema_ctx.relationships)
        for rel in self.schema_ctx.relationships:
            self.assertTrue(rel.id)
            self.assertTrue(rel.provenance)
        self.assertTrue(self.schema_ctx.join_paths)

    def test_intermediate_join_tables_included(self):
        # The plan for this question includes the JP-01 intermediate hop.
        self.assertIn("public.student_branch_campus", self.schema_ctx.table_names)

    def test_hist_session_scopes_to_hist(self):
        ctx = _ctx("Which companies made the most offers in the archive?", "2025-26")
        schema_ctx = schema_grounding.build_schema_context(ctx)
        self.assertEqual(schema_ctx.schema, "hist")
        for table in schema_ctx.tables:
            self.assertTrue(table.name.startswith("hist."), table.name)

    def test_prohibited_table_withheld(self):
        ctx = _ctx("How many active jobs are there?", "2026-27")
        ctx.retrieval_plan.expected_tables = ["public.jobs", "public.emailextractions"]
        schema_ctx = schema_grounding.build_schema_context(ctx)
        self.assertIn("public.jobs", schema_ctx.table_names)
        self.assertNotIn("public.emailextractions", schema_ctx.table_names)

    def test_unresolved_session_blocked(self):
        from jiit_chatbot.query_understanding.models import SessionContext, StructuredQueryContext, IntentCategory

        ctx = StructuredQueryContext(
            original_question="q",
            normalized_question="q",
            primary_intent=IntentCategory.JOB_OPPORTUNITIES,
            session_context=SessionContext(
                requested_sessions=[], is_resolved=False, target_schema="unresolved"
            ),
        )
        schema_ctx = schema_grounding.build_schema_context(ctx)
        self.assertFalse(schema_ctx.is_complete)
        self.assertEqual(schema_ctx.tables, [])
        self.assertTrue(schema_ctx.missing)

    def test_missing_column_dictionary_marked_not_complete(self):
        from jiit_chatbot.query_understanding.models import (
            IntentCategory,
            RetrievalPlan,
            SessionContext,
            StructuredQueryContext,
        )

        ctx = StructuredQueryContext(
            original_question="q",
            normalized_question="q",
            primary_intent=IntentCategory.JOB_OPPORTUNITIES,
            session_context=SessionContext(
                requested_sessions=["2026-27"], target_schema="public"
            ),
            retrieval_plan=RetrievalPlan(expected_tables=["public.__EFMigrationsHistory"]),
        )
        schema_ctx = schema_grounding.build_schema_context(ctx)
        # Prohibited/unknown table -> no grounded tables -> incomplete.
        self.assertFalse(schema_ctx.is_complete)
        self.assertEqual(schema_ctx.tables, [])


# ---------------------------------------------------------------------------
# Validator
# ---------------------------------------------------------------------------


class TestSqlValidator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = schema_grounding.build_schema_context(
            _ctx("How many active jobs are there?", "2026-27")
        )
        cls.company_ctx = schema_grounding.build_schema_context(
            _ctx("How many jobs does each company have?", "2026-27")
        )

    def _errors(self, sql, schema_ctx=None):
        errors, _usage = validate_sql(sql, schema_ctx or self.ctx)
        return errors

    def test_valid_select_passes(self):
        sql = "SELECT COUNT(*) AS cnt FROM public.jobs WHERE status = 'Active'"
        errors, usage = validate_sql(sql, self.ctx)
        self.assertEqual(errors, [])
        self.assertIn("public.jobs", usage.tables)
        self.assertIn("public.jobs.status", usage.columns)

    def test_select_star_rejected(self):
        self.assertTrue(any(e.startswith("select_star") for e in self._errors("SELECT * FROM public.jobs")))
        self.assertTrue(
            any(
                e.startswith("select_star")
                for e in self._errors("SELECT public.jobs.* FROM public.jobs")
            )
        )

    def test_multi_statement_rejected(self):
        errors = self._errors("SELECT COUNT(*) FROM public.jobs; SELECT 1")
        self.assertTrue(any(e.startswith("multi_statement") for e in errors), errors)

    def test_write_statements_rejected(self):
        for sql in (
            "DELETE FROM public.jobs",
            "UPDATE public.jobs SET status = 'x'",
            "INSERT INTO public.jobs (id) VALUES (1)",
            "DROP TABLE public.jobs",
            "TRUNCATE public.jobs",
        ):
            errors = self._errors(sql)
            self.assertTrue(
                any(e.startswith(("not_select_only", "forbidden_statement")) for e in errors),
                f"{sql}: {errors}",
            )

    def test_select_into_and_for_update_rejected(self):
        self.assertTrue(
            any(
                e.startswith("forbidden_statement")
                for e in self._errors("SELECT id INTO new_table FROM public.jobs")
            )
        )
        self.assertTrue(
            any(
                e.startswith("forbidden_statement")
                for e in self._errors("SELECT id FROM public.jobs FOR UPDATE")
            )
        )

    def test_unqualified_table_rejected(self):
        errors = self._errors("SELECT id FROM jobs")
        self.assertTrue(any(e.startswith("unqualified_table") for e in errors), errors)

    def test_cross_session_table_rejected(self):
        errors = self._errors("SELECT id FROM hist.jobs")
        self.assertTrue(
            any(e.startswith(("cross_session_table", "unknown_table")) for e in errors), errors
        )

    def test_unknown_column_rejected(self):
        errors = self._errors("SELECT made_up_column FROM public.jobs")
        self.assertTrue(any(e.startswith("unknown_column") for e in errors), errors)

    def test_dangerous_functions_rejected(self):
        for sql in (
            "SELECT pg_sleep(10) FROM public.jobs",
            "SELECT nextval('seq') FROM public.jobs",
            "SELECT lo_import('/etc/passwd') FROM public.jobs",
        ):
            errors = self._errors(sql)
            self.assertTrue(
                any(
                    e.startswith(("dangerous_function", "function_not_allowed", "database_function_not_allowed"))
                    for e in errors
                ),
                f"{sql}: {errors}",
            )

    def test_unsafe_builtin_rejected(self):
        errors = self._errors("SELECT md5(company) FROM public.jobs")
        self.assertTrue(any(e.startswith("function_not_allowed") for e in errors), errors)

    def test_identity_column_must_be_aggregated(self):
        errors = self._errors(
            "SELECT student_roll_no FROM public.job_placed_students"
        )
        self.assertTrue(any(e.startswith("pii_column_not_aggregated") for e in errors), errors)

    def test_identity_column_inside_count_allowed(self):
        errors = self._errors(
            "SELECT COUNT(DISTINCT student_roll_no) AS placed FROM public.job_placed_students"
        )
        self.assertEqual(errors, [], errors)

    def test_forbidden_column_rejected_even_in_aggregate(self):
        # A credential-style column must never be referenced at all.
        ctx = self.ctx
        from jiit_chatbot.text_to_sql.models import GroundedColumn, GroundedTable

        table = GroundedTable(
            name="public.jobs",
            columns=[
                GroundedColumn(table="public.jobs", name="id"),
                GroundedColumn(
                    table="public.jobs",
                    name="api_key",
                    sensitivity=SENSITIVITY_FORBIDDEN,
                ),
            ],
        )
        ctx.tables = [table]
        errors = self._errors("SELECT COUNT(api_key) FROM public.jobs", ctx)
        self.assertTrue(any(e.startswith("forbidden_column") for e in errors), errors)
        # restore for other tests in this class
        ctx.tables = schema_grounding.build_schema_context(
            _ctx("How many active jobs are there?", "2026-27")
        ).tables

    def test_cte_with_alias_resolves(self):
        sql = """
        WITH recent AS (
            SELECT id, company FROM public.jobs WHERE status = 'Active'
        )
        SELECT company, COUNT(*) AS job_count
        FROM recent
        GROUP BY company
        ORDER BY job_count DESC
        LIMIT 5
        """
        errors, usage = validate_sql(sql, self.ctx)
        self.assertEqual(errors, [], errors)
        self.assertIn("public.jobs", usage.tables)

    def test_subquery_and_nested_select(self):
        sql = """
        SELECT COUNT(*) AS cnt FROM public.jobs
        WHERE id IN (SELECT id FROM public.jobs WHERE status = 'Active')
        """
        errors, usage = validate_sql(sql, self.ctx)
        self.assertEqual(errors, [], errors)
        self.assertIn("public.jobs", usage.tables)

    def test_quoted_identifier_case_sensitive(self):
        # "STATUS" (quoted, wrong case) is not the documented status column.
        errors = self._errors('SELECT "STATUS" FROM public.jobs')
        self.assertTrue(any(e.startswith("unknown_column") for e in errors), errors)
        # unquoted STATUS folds to status and is valid
        errors = self._errors("SELECT STATUS FROM public.jobs")
        self.assertEqual(errors, [], errors)

    def test_implicit_join_rejected(self):
        errors = self._errors(
            "SELECT j.id FROM public.jobs j, public.companies c"
        )
        self.assertTrue(any(e.startswith("implicit_join") for e in errors), errors)

    def test_undocumented_join_rejected(self):
        # jobs -> student_branch_campus is not a documented direct step.
        errors = self._errors(
            "SELECT j.id FROM public.jobs j JOIN public.student_branch_campus s ON j.id = s.roll_no"
        )
        self.assertTrue(any(e.startswith("undocumented_join") for e in errors), errors)

    def test_documented_join_passes(self):
        sql = """
        SELECT c.name, COUNT(*) AS job_count
        FROM public.jobs j
        JOIN public.companies c
          ON fn_norm_company_v1(j.company) = fn_norm_company_v1(c.name)
        GROUP BY c.name
        ORDER BY job_count DESC
        LIMIT 10
        """
        errors, usage = validate_sql(sql, self.company_ctx)
        self.assertEqual(errors, [], errors)
        self.assertIn("public.jobs", usage.tables)
        self.assertIn("public.companies", usage.tables)

    def test_join_predicate_missing_side_rejected(self):
        # ON references only the left side; the right side is never mentioned.
        sql = """
        SELECT c.name FROM public.jobs j
        JOIN public.companies c ON j.id = j.id
        """
        errors = self._errors(sql, self.company_ctx)
        self.assertTrue(
            any(e.startswith("join_predicate_missing_side") for e in errors),
            errors,
        )

    def test_system_catalog_rejected(self):
        errors = self._errors("SELECT relname FROM pg_catalog.pg_class")
        self.assertTrue(
            any(e.startswith(("system_catalog", "unknown_table")) for e in errors), errors
        )

    def test_empty_and_garbage_sql(self):
        self.assertTrue(self._errors("")[0].startswith("parse_error"))
        self.assertTrue(self._errors("   ")[0].startswith("parse_error"))
        self.assertTrue(self._errors("SELECT FROM WHERE")[0].startswith("parse_error"))

    def test_no_auto_repair_is_a_property_of_the_api(self):
        # The validator returns errors and never a rewritten statement.
        errors, usage = validate_sql("DELETE FROM public.jobs", self.ctx)
        self.assertTrue(errors)
        # usage carries only read metadata; there is no "repaired_sql" field.
        self.assertEqual(set(usage.to_dict().keys()), {"tables", "columns"})


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------


class TestSqlGeneration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema_ctx = schema_grounding.build_schema_context(
            _ctx("How many active jobs are there?", "2026-27")
        )

    def test_prompt_contains_trusted_context(self):
        from jiit_chatbot.text_to_sql.sql_generator import build_prompt

        prompt = build_prompt("How many active jobs?", self.schema_ctx)
        self.assertIn("2026-27", prompt)
        self.assertIn("public.jobs", prompt)
        self.assertIn("SELECT *", prompt)  # constraint text mentions the ban
        self.assertIn("OUTPUT CONTRACT", prompt)
        self.assertNotIn("GEMINI_API_KEY", prompt)

    def test_successful_draft(self):
        from jiit_chatbot.text_to_sql.sql_generator import generate_sql

        llm = StubLLM(_good_payload())
        draft = generate_sql("How many active jobs?", self.schema_ctx, llm)
        self.assertEqual(draft.status, SqlGenerationStatus.GENERATED)
        self.assertTrue(draft.sql)

    def test_clarification_draft_carries_no_sql(self):
        from jiit_chatbot.text_to_sql.sql_generator import generate_sql

        llm = StubLLM(
            _good_payload(
                status="clarification_required",
                sql="SELECT 1 FROM public.jobs",
                requires_clarification=True,
                clarification_question="Which session?",
                missing_context=["academic_session"],
            )
        )
        draft = generate_sql("q", self.schema_ctx, llm)
        self.assertEqual(draft.status, SqlGenerationStatus.CLARIFICATION_REQUIRED)
        self.assertIsNone(draft.sql)

    def test_generated_with_missing_context_becomes_clarification(self):
        from jiit_chatbot.text_to_sql.sql_generator import generate_sql

        llm = StubLLM(_good_payload(missing_context=["roll number of the student"]))
        draft = generate_sql("q", self.schema_ctx, llm)
        self.assertEqual(draft.status, SqlGenerationStatus.CLARIFICATION_REQUIRED)
        self.assertIsNone(draft.sql)

    def test_model_session_schema_ignored(self):
        from jiit_chatbot.text_to_sql.sql_generator import generate_sql

        llm = StubLLM(_good_payload(session="2025-26", schema="hist"))
        draft = generate_sql("q", self.schema_ctx, llm)
        self.assertEqual(draft.status, SqlGenerationStatus.GENERATED)
        self.assertTrue(any("resolver is authoritative" in n for n in draft.notes))

    def test_invalid_json_fails(self):
        from jiit_chatbot.text_to_sql.sql_generator import generate_sql

        draft = generate_sql("q", self.schema_ctx, StubLLM("not json at all"))
        self.assertEqual(draft.status, SqlGenerationStatus.FAILED)
        self.assertIsNone(draft.sql)

    def test_unknown_status_fails(self):
        from jiit_chatbot.text_to_sql.sql_generator import generate_sql

        draft = generate_sql("q", self.schema_ctx, StubLLM(_good_payload(status="banana")))
        self.assertEqual(draft.status, SqlGenerationStatus.FAILED)
        self.assertIsNone(draft.sql)

    def test_oversized_sql_fails(self):
        from jiit_chatbot.text_to_sql.sql_generator import generate_sql

        draft = generate_sql(
            "q", self.schema_ctx, StubLLM(_good_payload(sql="SELECT " + "a" * 9000))
        )
        self.assertEqual(draft.status, SqlGenerationStatus.FAILED)

    def test_provider_error_does_not_raise(self):
        from jiit_chatbot.text_to_sql.sql_generator import generate_sql

        class Boom:
            is_available = True

            def complete(self, prompt):
                raise RuntimeError("network down")

        draft = generate_sql("q", self.schema_ctx, Boom())
        self.assertEqual(draft.status, SqlGenerationStatus.FAILED)

    def test_unavailable_provider_does_not_raise(self):
        from jiit_chatbot.text_to_sql.sql_generator import generate_sql

        class NoKey:
            is_available = False

            def complete(self, prompt):
                raise AssertionError("must not be called")

        draft = generate_sql("q", self.schema_ctx, NoKey())
        self.assertEqual(draft.status, SqlGenerationStatus.FAILED)
        self.assertIn("provider_unavailable", draft.notes)

    def test_none_provider_does_not_raise(self):
        from jiit_chatbot.text_to_sql.sql_generator import generate_sql

        draft = generate_sql("q", self.schema_ctx, None)
        self.assertEqual(draft.status, SqlGenerationStatus.FAILED)


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


class TestServiceOrchestration(unittest.TestCase):
    def _service(self, payload=None):
        return TextToSqlService(
            router=QueryRouter(), llm=StubLLM(payload or _good_payload())
        )

    def test_valid_sql_returns_generated_preview(self):
        svc = self._service()
        result = svc.generate_preview("How many active jobs are there?", "2026-27")
        self.assertEqual(result.status, SqlGenerationStatus.GENERATED)
        self.assertTrue(result.sql)
        self.assertIn("public.jobs", result.tables_used)
        self.assertEqual(result.session, "2026-27")
        self.assertEqual(result.schema, "public")
        self.assertIs(result.executed, False)
        self.assertEqual(validate_sql_preview(result.to_dict()), [])

    def test_invalid_sql_never_reaches_preview(self):
        # The stub returns SQL that violates the rules (SELECT *).
        svc = self._service(_good_payload(sql="SELECT * FROM public.jobs"))
        result = svc.generate_preview("How many active jobs are there?", "2026-27")
        self.assertEqual(result.status, SqlGenerationStatus.FAILED)
        self.assertIsNone(result.sql)
        self.assertTrue(result.validation_errors)
        self.assertIs(result.executed, False)

    def test_write_sql_never_reaches_preview(self):
        svc = self._service(_good_payload(sql="DELETE FROM public.jobs"))
        result = svc.generate_preview("How many active jobs are there?", "2026-27")
        self.assertEqual(result.status, SqlGenerationStatus.FAILED)
        self.assertIsNone(result.sql)
        self.assertIs(result.executed, False)

    def test_cross_session_sql_never_reaches_preview(self):
        svc = self._service(
            _good_payload(sql="SELECT COUNT(*) FROM hist.jobs")
        )
        result = svc.generate_preview("How many active jobs are there?", "2026-27")
        self.assertEqual(result.status, SqlGenerationStatus.FAILED)
        self.assertIsNone(result.sql)
        self.assertIs(result.executed, False)

    def test_session_and_schema_come_from_resolver_not_llm(self):
        svc = self._service(_good_payload(session="2025-26", schema="hist"))
        result = svc.generate_preview("How many active jobs are there?", "2026-27")
        self.assertEqual(result.session, "2026-27")
        self.assertEqual(result.schema, "public")

    def test_refusal_blocks_generation_before_llm(self):
        svc = self._service()
        result = svc.generate_preview("Show the admin worker credentials table", "2026-27")
        self.assertIn(
            result.status,
            (SqlGenerationStatus.UNSUPPORTED, SqlGenerationStatus.CLARIFICATION_REQUIRED, SqlGenerationStatus.FAILED),
        )
        self.assertIsNone(result.sql)
        self.assertIs(result.executed, False)

    def test_ambiguous_question_asks_clarification(self):
        svc = self._service()
        result = svc.generate_preview("Show placement data", "2026-27")
        # Either the router flags ambiguity or the plan is empty; never fabricated SQL.
        if result.status == SqlGenerationStatus.CLARIFICATION_REQUIRED:
            self.assertTrue(result.requires_clarification)
            self.assertTrue(result.clarification_question)
        self.assertIs(result.executed, False)

    def test_unavailable_llm_fails_gracefully(self):
        class NoKey:
            is_available = False

            def complete(self, prompt):
                raise AssertionError("must not be called")

        svc = TextToSqlService(router=QueryRouter(), llm=NoKey())
        result = svc.generate_preview("How many active jobs are there?", "2026-27")
        self.assertEqual(result.status, SqlGenerationStatus.FAILED)
        self.assertIsNone(result.sql)
        self.assertIs(result.executed, False)

    def test_empty_question_fails_without_calling_router(self):
        class ExplodingRouter:
            def process_query(self, *args, **kwargs):
                raise AssertionError("router must not run")

        svc = TextToSqlService(router=ExplodingRouter(), llm=StubLLM(_good_payload()))
        result = svc.generate_preview("   ")
        self.assertEqual(result.status, SqlGenerationStatus.FAILED)
        self.assertIs(result.executed, False)

    def test_pipeline_exception_becomes_failed_result(self):
        class ExplodingRouter:
            def process_query(self, *args, **kwargs):
                raise RuntimeError("boom")

        svc = TextToSqlService(router=ExplodingRouter(), llm=StubLLM(_good_payload()))
        result = svc.generate_preview("How many active jobs are there?", "2026-27")
        self.assertEqual(result.status, SqlGenerationStatus.FAILED)
        self.assertIs(result.executed, False)

    def test_every_status_keeps_executed_false(self):
        payloads = [
            _good_payload(),
            _good_payload(status="clarification_required", sql=None, requires_clarification=True),
            _good_payload(status="unsupported", sql=None, explanation="no"),
            _good_payload(status="failed", sql=None, explanation="no"),
        ]
        for payload in payloads:
            svc = self._service(payload)
            result = svc.generate_preview("How many active jobs are there?", "2026-27")
            self.assertIs(result.executed, False, payload["status"])

    def test_service_rejects_multi_session_question(self):
        svc = self._service()
        result = svc.generate_preview(
            "Compare 2025-26 and 2026-27 placements", "2026-27"
        )
        self.assertIsNone(result.sql)
        self.assertIs(result.executed, False)
        self.assertIn(
            result.status,
            (
                SqlGenerationStatus.UNSUPPORTED,
                SqlGenerationStatus.CLARIFICATION_REQUIRED,
                SqlGenerationStatus.FAILED,
            ),
        )


# ---------------------------------------------------------------------------
# No-execution guarantee
# ---------------------------------------------------------------------------


class TestNoExecution(unittest.TestCase):
    def test_execution_disabled_constant(self):
        self.assertIs(EXECUTION_DISABLED, True)

    def test_execute_sql_always_raises(self):
        for args in ((), ("SELECT 1",), ("SELECT 1", {"cursor": None})):
            with self.assertRaises(NotImplementedError):
                execute_sql(*args)

    def test_preview_never_claims_execution(self):
        svc = TextToSqlService(router=QueryRouter(), llm=StubLLM(_good_payload()))
        result = svc.generate_preview("How many active jobs are there?", "2026-27")
        self.assertIs(result.executed, False)
        self.assertIs(result.to_dict()["executed"], False)

    def test_package_has_no_database_imports(self):
        # The prototype must not pull in a DB driver or an ORM session.
        import jiit_chatbot.text_to_sql
        import jiit_chatbot.text_to_sql.service as service_module
        import jiit_chatbot.text_to_sql.sql_validator as validator_module

        for module in (jiit_chatbot.text_to_sql, service_module, validator_module):
            source = Path(module.__file__).read_text(encoding="utf-8").lower()
            for banned in ("psycopg2", "sqlalchemy", "asyncpg", "pg8000", "create_engine", "cursor.execute"):
                self.assertNotIn(banned, source, f"{module.__name__} must not import {banned}")

    def test_result_has_no_execution_fields_beyond_flag(self):
        payload = SqlPreviewResult(status=SqlGenerationStatus.GENERATED, sql="SELECT 1").to_dict()
        self.assertNotIn("rows", payload)
        self.assertNotIn("result", payload)
        self.assertNotIn("data", payload)


if __name__ == "__main__":
    unittest.main(verbosity=2)
