"""LLM-based grading for evaluation."""

import logging
from typing import Any
from pydantic import BaseModel, Field
from openai import OpenAI

logger = logging.getLogger(__name__)


class GradeResult(BaseModel):
    """Structured grading result."""

    score: float = Field(ge=0, le=1, description="Score from 0 to 1")
    correct: bool = Field(description="Whether the answer is correct")
    reasoning: str = Field(description="Explanation of the grade")
    feedback: str = Field(description="Feedback for improvement")


GRADING_PROMPT = """You are an expert evaluator for a data analysis agent. Grade the following response.

## Question
{question}

## Expected Answer
{expected}

## Actual Response
{actual}

## Grading Criteria
1. **Correctness** (40%): Does the response correctly answer the question?
2. **Completeness** (20%): Does it cover all aspects of the question?
3. **Accuracy** (20%): Are the numbers and facts accurate?
4. **Clarity** (10%): Is the response clear and well-organized?
5. **Insight** (10%): Does it provide useful insights beyond the basic answer?

Provide a score from 0 to 1, whether the answer is correct, reasoning for your grade, and constructive feedback."""


class LLMGrader:
    """Use LLM to grade agent responses."""

    def __init__(self, model: str = "gpt-4o"):
        self.model = model
        self.client = OpenAI()

    def grade(
        self,
        question: str,
        expected: str,
        actual: str,
    ) -> GradeResult:
        """
        Grade an agent response using LLM.

        Args:
            question: The original question
            expected: Expected/reference answer
            actual: Actual agent response

        Returns:
            GradeResult with score and feedback
        """
        prompt = GRADING_PROMPT.format(
            question=question,
            expected=expected,
            actual=actual,
        )

        try:
            response = self.client.beta.chat.completions.parse(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert evaluator. Provide fair, constructive grades."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format=GradeResult,
                temperature=0.1,
            )

            result = response.choices[0].message.parsed
            if result is None:
                return GradeResult(
                    score=0.0,
                    correct=False,
                    reasoning="Failed to parse grading response",
                    feedback="",
                )
            return result

        except Exception as e:
            logger.exception("LLM grading failed")
            return GradeResult(
                score=0.0,
                correct=False,
                reasoning=f"Grading error: {str(e)}",
                feedback="",
            )

    def grade_sql(
        self,
        question: str,
        expected_sql: str,
        actual_sql: str,
        expected_results: str | None = None,
        actual_results: str | None = None,
    ) -> GradeResult:
        """
        Grade SQL generation specifically.

        Args:
            question: Original question
            expected_sql: Expected SQL query
            actual_sql: Generated SQL query
            expected_results: Expected query results
            actual_results: Actual query results

        Returns:
            GradeResult with SQL-specific feedback
        """
        prompt = f"""Grade the following SQL generation.

## Question
{question}

## Expected SQL
```sql
{expected_sql}
```

## Generated SQL
```sql
{actual_sql}
```
"""

        if expected_results and actual_results:
            prompt += f"""
## Expected Results
{expected_results}

## Actual Results
{actual_results}
"""

        prompt += """
## Grading Criteria
1. **Correctness** (50%): Does the SQL correctly answer the question?
2. **Semantic Equivalence** (20%): Even if different, does it produce the same results?
3. **Efficiency** (15%): Is the query reasonably efficient?
4. **Style** (15%): Is the SQL readable and well-formatted?

The most important factor is whether the query produces correct results.
"""

        try:
            response = self.client.beta.chat.completions.parse(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a SQL expert evaluator."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format=GradeResult,
                temperature=0.1,
            )

            result = response.choices[0].message.parsed
            if result is None:
                return GradeResult(
                    score=0.0,
                    correct=False,
                    reasoning="Failed to parse SQL grading response",
                    feedback="",
                )
            return result

        except Exception as e:
            logger.exception("SQL grading failed")
            return GradeResult(
                score=0.0,
                correct=False,
                reasoning=f"Grading error: {str(e)}",
                feedback="",
            )

    def grade_batch(
        self,
        evaluations: list[dict[str, str]],
    ) -> list[GradeResult]:
        """
        Grade multiple evaluations.

        Args:
            evaluations: List of dicts with 'question', 'expected', 'actual'

        Returns:
            List of GradeResults
        """
        results = []
        for eval_item in evaluations:
            result = self.grade(
                question=eval_item["question"],
                expected=eval_item["expected"],
                actual=eval_item["actual"],
            )
            results.append(result)
        return results
