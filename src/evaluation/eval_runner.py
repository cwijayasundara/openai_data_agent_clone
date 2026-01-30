"""Evaluation runner for testing the data agent."""

import logging
import json
from pathlib import Path
from typing import Any
from dataclasses import dataclass, field, asdict
from datetime import datetime
import yaml

from src.agents.data_agent import create_data_agent, DataAgentConfig, run_agent_sync
from src.tools.sql_executor import execute_sql
from src.evaluation.comparator import SQLComparator, DataFrameComparator
from src.evaluation.grader import LLMGrader, GradeResult

logger = logging.getLogger(__name__)


@dataclass
class EvalCase:
    """A single evaluation test case."""

    id: str
    question: str
    expected_sql: str | None = None
    expected_answer: str | None = None
    category: str = "general"
    difficulty: str = "medium"
    tags: list[str] = field(default_factory=list)


@dataclass
class EvalResult:
    """Result of a single evaluation."""

    case_id: str
    question: str
    success: bool
    actual_response: str
    actual_sql: str | None = None
    sql_match: bool = False
    sql_similarity: float = 0.0
    results_match: bool = False
    llm_score: float = 0.0
    llm_correct: bool = False
    llm_feedback: str = ""
    error: str | None = None
    execution_time: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EvalSummary:
    """Summary of evaluation results."""

    total_cases: int = 0
    passed: int = 0
    failed: int = 0
    errors: int = 0
    avg_score: float = 0.0
    avg_sql_similarity: float = 0.0
    by_category: dict[str, dict[str, int]] = field(default_factory=dict)
    by_difficulty: dict[str, dict[str, int]] = field(default_factory=dict)


class EvalRunner:
    """Run evaluations against the data agent."""

    def __init__(
        self,
        db_path: str = "./data/sample_warehouse/financial.duckdb",
        use_llm_grading: bool = True,
        model: str = "gpt-4o",
    ):
        self.db_path = db_path
        self.use_llm_grading = use_llm_grading
        self.config = DataAgentConfig(db_path=db_path, model=model)
        self.agent = None
        self.grader = LLMGrader(model=model) if use_llm_grading else None
        self.sql_comparator = SQLComparator()
        self.df_comparator = DataFrameComparator()

    def _get_agent(self):
        """Get or create the agent."""
        if self.agent is None:
            self.agent = create_data_agent(config=self.config)
        return self.agent

    def load_eval_suite(self, suite_path: str) -> list[EvalCase]:
        """
        Load evaluation cases from a YAML file.

        Args:
            suite_path: Path to YAML file with test cases

        Returns:
            List of EvalCase objects
        """
        path = Path(suite_path)
        if not path.exists():
            raise FileNotFoundError(f"Eval suite not found: {suite_path}")

        with open(path) as f:
            data = yaml.safe_load(f)

        cases = []
        for item in data.get("cases", []):
            cases.append(EvalCase(
                id=item.get("id", f"case_{len(cases)}"),
                question=item["question"],
                expected_sql=item.get("expected_sql"),
                expected_answer=item.get("expected_answer"),
                category=item.get("category", "general"),
                difficulty=item.get("difficulty", "medium"),
                tags=item.get("tags", []),
            ))

        return cases

    def run_case(self, case: EvalCase) -> EvalResult:
        """
        Run a single evaluation case.

        Args:
            case: The test case to run

        Returns:
            EvalResult with evaluation details
        """
        import time

        result = EvalResult(
            case_id=case.id,
            question=case.question,
            success=False,
            actual_response="",
        )

        start_time = time.time()

        try:
            # Run the agent
            agent = self._get_agent()
            response = run_agent_sync(agent, case.question)
            result.actual_response = response

            # Extract SQL from response if present
            import re
            sql_match = re.search(r"```sql\n(.*?)\n```", response, re.DOTALL)
            if sql_match:
                result.actual_sql = sql_match.group(1)

            # Compare SQL if expected SQL provided
            if case.expected_sql and result.actual_sql:
                sql_comparison = self.sql_comparator.compare(
                    case.expected_sql,
                    result.actual_sql,
                )
                result.sql_match = sql_comparison["match"]
                result.sql_similarity = sql_comparison["similarity"]

                # Compare results if SQL is different
                if not result.sql_match:
                    try:
                        expected_result = execute_sql(
                            case.expected_sql,
                            db_path=self.db_path,
                            return_format="json",
                        )
                        actual_result = execute_sql(
                            result.actual_sql,
                            db_path=self.db_path,
                            return_format="json",
                        )

                        if expected_result["success"] and actual_result["success"]:
                            import pandas as pd
                            df1 = pd.DataFrame(expected_result["data"])
                            df2 = pd.DataFrame(actual_result["data"])
                            df_comparison = self.df_comparator.compare(df1, df2)
                            result.results_match = df_comparison["match"]
                    except Exception as e:
                        logger.warning(f"Results comparison failed: {e}")

            # LLM grading
            if self.use_llm_grading and self.grader and case.expected_answer:
                grade = self.grader.grade(
                    question=case.question,
                    expected=case.expected_answer,
                    actual=response,
                )
                result.llm_score = grade.score
                result.llm_correct = grade.correct
                result.llm_feedback = grade.feedback

            # Determine success
            result.success = (
                result.sql_match
                or result.results_match
                or result.llm_correct
                or result.llm_score >= 0.7
            )

        except Exception as e:
            result.error = str(e)
            logger.exception(f"Error running case {case.id}")

        result.execution_time = time.time() - start_time
        return result

    def run_suite(
        self,
        suite_path: str,
        output_path: str | None = None,
    ) -> tuple[list[EvalResult], EvalSummary]:
        """
        Run a full evaluation suite.

        Args:
            suite_path: Path to YAML file with test cases
            output_path: Optional path to save results

        Returns:
            Tuple of (results list, summary)
        """
        cases = self.load_eval_suite(suite_path)
        results = []
        summary = EvalSummary(total_cases=len(cases))

        logger.info(f"Running {len(cases)} evaluation cases...")

        for i, case in enumerate(cases):
            logger.info(f"Running case {i+1}/{len(cases)}: {case.id}")
            result = self.run_case(case)
            results.append(result)

            # Update summary
            if result.error:
                summary.errors += 1
            elif result.success:
                summary.passed += 1
            else:
                summary.failed += 1

            # Track by category
            if case.category not in summary.by_category:
                summary.by_category[case.category] = {"passed": 0, "failed": 0}
            if result.success:
                summary.by_category[case.category]["passed"] += 1
            else:
                summary.by_category[case.category]["failed"] += 1

            # Track by difficulty
            if case.difficulty not in summary.by_difficulty:
                summary.by_difficulty[case.difficulty] = {"passed": 0, "failed": 0}
            if result.success:
                summary.by_difficulty[case.difficulty]["passed"] += 1
            else:
                summary.by_difficulty[case.difficulty]["failed"] += 1

        # Calculate averages
        scores = [r.llm_score for r in results if r.llm_score > 0]
        if scores:
            summary.avg_score = sum(scores) / len(scores)

        similarities = [r.sql_similarity for r in results if r.sql_similarity > 0]
        if similarities:
            summary.avg_sql_similarity = sum(similarities) / len(similarities)

        # Save results if output path provided
        if output_path:
            self._save_results(results, summary, output_path)

        return results, summary

    def _save_results(
        self,
        results: list[EvalResult],
        summary: EvalSummary,
        output_path: str,
    ):
        """Save evaluation results to file."""
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "timestamp": datetime.now().isoformat(),
            "summary": asdict(summary),
            "results": [r.to_dict() for r in results],
        }

        with open(output, "w") as f:
            json.dump(data, f, indent=2)

        logger.info(f"Results saved to {output_path}")

    def print_summary(self, summary: EvalSummary):
        """Print a formatted summary."""
        print("\n" + "=" * 50)
        print("EVALUATION SUMMARY")
        print("=" * 50)
        print(f"Total cases: {summary.total_cases}")
        print(f"Passed: {summary.passed} ({100*summary.passed/summary.total_cases:.1f}%)")
        print(f"Failed: {summary.failed}")
        print(f"Errors: {summary.errors}")
        print(f"Avg LLM Score: {summary.avg_score:.2f}")
        print(f"Avg SQL Similarity: {summary.avg_sql_similarity:.2f}")

        if summary.by_category:
            print("\nBy Category:")
            for cat, stats in summary.by_category.items():
                total = stats["passed"] + stats["failed"]
                pct = 100 * stats["passed"] / total if total > 0 else 0
                print(f"  {cat}: {stats['passed']}/{total} ({pct:.1f}%)")

        if summary.by_difficulty:
            print("\nBy Difficulty:")
            for diff, stats in summary.by_difficulty.items():
                total = stats["passed"] + stats["failed"]
                pct = 100 * stats["passed"] / total if total > 0 else 0
                print(f"  {diff}: {stats['passed']}/{total} ({pct:.1f}%)")

        print("=" * 50)


def main():
    """CLI entry point for running evaluations."""
    import argparse

    parser = argparse.ArgumentParser(description="Run data agent evaluations")
    parser.add_argument(
        "--suite",
        type=str,
        default="./data/evals/financial_queries.yaml",
        help="Path to evaluation suite YAML",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="./data/eval_results/results.json",
        help="Path to save results",
    )
    parser.add_argument(
        "--db",
        type=str,
        default="./data/sample_warehouse/financial.duckdb",
        help="Path to database",
    )
    parser.add_argument(
        "--no-llm-grading",
        action="store_true",
        help="Disable LLM-based grading",
    )

    args = parser.parse_args()

    runner = EvalRunner(
        db_path=args.db,
        use_llm_grading=not args.no_llm_grading,
    )

    results, summary = runner.run_suite(args.suite, args.output)
    runner.print_summary(summary)


if __name__ == "__main__":
    main()
