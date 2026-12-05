"""Text-to-SQL prototype: grounded SQL *previews* only, never executed.

Public entry point::

    from jiit_chatbot.text_to_sql import TextToSqlService
    preview = TextToSqlService().generate_preview("How many active jobs?")
    preview.to_dict()   # status, sql (validated or None), session, ... executed=False
"""

from .models import (
    GroundedColumn,
    GroundedFunction,
    GroundedJoinPath,
    GroundedRelationship,
    GroundedRule,
    GroundedTable,
    SchemaContext,
    SqlDraft,
    SqlGenerationStatus,
    SqlPreviewResult,
    SqlUsage,
    validate_sql_preview,
)
from .service import EXECUTION_DISABLED, TextToSqlService, execute_sql

__all__ = [
    "EXECUTION_DISABLED",
    "GroundedColumn",
    "GroundedFunction",
    "GroundedJoinPath",
    "GroundedRelationship",
    "GroundedRule",
    "GroundedTable",
    "SchemaContext",
    "SqlDraft",
    "SqlGenerationStatus",
    "SqlPreviewResult",
    "SqlUsage",
    "TextToSqlService",
    "execute_sql",
    "validate_sql_preview",
]
