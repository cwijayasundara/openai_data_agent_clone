"""Text-to-SQL generation using structured outputs."""

import logging
from typing import Any
from pydantic import BaseModel, Field
from openai import OpenAI

logger = logging.getLogger(__name__)


class SQLQuery(BaseModel):
    """Structured output for SQL generation."""

    thinking: str = Field(
        description="Step-by-step reasoning about how to construct the query"
    )
    query: str = Field(description="The generated SQL query")
    tables_used: list[str] = Field(description="List of tables used in the query")
    confidence: float = Field(
        description="Confidence score 0-1 for the generated query",
        ge=0,
        le=1
    )
    assumptions: list[str] = Field(
        default_factory=list,
        description="Assumptions made when generating the query"
    )


SQL_GENERATION_PROMPT = """You are an expert SQL analyst. Generate a SQL query based on the user's question and the provided schema.

## Database Schema
{schema}

## Table Descriptions
{annotations}

## Relevant Context
{context}

## Guidelines
1. Use clear, readable SQL with proper formatting
2. Prefer explicit JOINs over implicit joins
3. Always include appropriate WHERE clauses
4. Use table aliases for readability
5. Handle NULL values appropriately
6. Use appropriate aggregations (SUM, COUNT, AVG, etc.)
7. For financial data, be careful with:
   - Debit/Credit conventions (debits increase assets/expenses, credits increase liabilities/equity/revenue)
   - Date ranges and fiscal periods
   - Currency and decimal precision

## User Question
{question}

Generate the SQL query to answer this question."""


def generate_sql(
    question: str,
    schema: str,
    annotations: str = "",
    context: str = "",
    model: str = "gpt-4o",
) -> dict[str, Any]:
    """
    Generate SQL from natural language using structured outputs.

    Args:
        question: User's natural language question
        schema: Database schema information
        annotations: Human annotations for tables/columns
        context: Additional context from RAG or memory
        model: OpenAI model to use

    Returns:
        Dictionary with generated SQL and metadata
    """
    client = OpenAI()

    prompt = SQL_GENERATION_PROMPT.format(
        schema=schema,
        annotations=annotations or "No additional annotations available.",
        context=context or "No additional context available.",
        question=question,
    )

    try:
        response = client.beta.chat.completions.parse(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert SQL analyst specializing in financial data."
                },
                {"role": "user", "content": prompt}
            ],
            response_format=SQLQuery,
            temperature=0.1,
        )

        result = response.choices[0].message.parsed
        if result is None:
            return {
                "success": False,
                "error": "Failed to parse SQL generation response",
                "query": None,
            }

        return {
            "success": True,
            "query": result.query,
            "thinking": result.thinking,
            "tables_used": result.tables_used,
            "confidence": result.confidence,
            "assumptions": result.assumptions,
        }

    except Exception as e:
        logger.exception("SQL generation failed")
        return {
            "success": False,
            "error": str(e),
            "query": None,
        }


def refine_sql(
    original_query: str,
    error_message: str,
    schema: str,
    model: str = "gpt-4o",
) -> dict[str, Any]:
    """
    Refine a SQL query that produced an error.

    Args:
        original_query: The SQL query that failed
        error_message: The error message received
        schema: Database schema information
        model: OpenAI model to use

    Returns:
        Dictionary with refined SQL and explanation
    """
    client = OpenAI()

    prompt = f"""The following SQL query produced an error. Please fix it.

## Original Query
```sql
{original_query}
```

## Error Message
{error_message}

## Database Schema
{schema}

Analyze the error and provide a corrected query. Explain what was wrong and how you fixed it."""

    try:
        response = client.beta.chat.completions.parse(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert SQL debugger."
                },
                {"role": "user", "content": prompt}
            ],
            response_format=SQLQuery,
            temperature=0.1,
        )

        result = response.choices[0].message.parsed
        if result is None:
            return {
                "success": False,
                "error": "Failed to parse SQL refinement response",
                "query": None,
            }

        return {
            "success": True,
            "query": result.query,
            "thinking": result.thinking,
            "tables_used": result.tables_used,
            "confidence": result.confidence,
            "explanation": result.thinking,
        }

    except Exception as e:
        logger.exception("SQL refinement failed")
        return {
            "success": False,
            "error": str(e),
            "query": None,
        }
